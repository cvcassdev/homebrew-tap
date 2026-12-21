class Sdrconnect < Formula
  desc "SDRplay software-defined radio receiver and RigControl suite"
  homepage "https://www.sdrplay.com"
  version "136f71c1e"
  license :cannot_represent

  base_url = "https://www.sdrplay.com" + "/software"

  livecheck do
    url "#{base_url}/install.sh"
    regex(/SDRCONNECT_GITBUILD=["']?([0-9a-f]+)["']?/i)
  end

  on_linux do
    if Hardware::CPU.intel?
      url "#{base_url}/sdrconnect_linux-x64_136f71c1e.tar.gz"
      sha256 "f7de570d01636e8b59675cc5a59d21df8a7143da27521c01e10e8dc0131797de"

      resource "rigcontrol" do
        url "#{base_url}/rigcontrol_linux-x64_67e0f84.tar.gz"
        sha256 "dc6dffc278613fd077698bdd856121ab40f3c4c53f91dc3e3945dc7fb3d0118f"
      end
    elsif Hardware::CPU.arm?
      url "#{base_url}/sdrconnect_linux-arm64_136f71c1e.tar.gz"
      sha256 "REPLACE_WITH_ARM64_HASH_IF_NEEDED"

      resource "rigcontrol" do
        url "#{base_url}/rigcontrol_linux-arm64_67e0f84.tar.gz"
        sha256 "REPLACE_WITH_ARM64_HASH_IF_NEEDED"
      end
    end
  end

  depends_on :linux
  depends_on "alsa-lib"
  depends_on "hamlib"
  depends_on "lame"
  depends_on "libusb"
  depends_on "systemd"
  depends_on "util-linux"

  def install
    libexec.install Dir["*"]
    (libexec/"rigcontrol").install resource("rigcontrol")

    lib_env = { LD_LIBRARY_PATH: "#{HOMEBREW_PREFIX}/lib:${LD_LIBRARY_PATH}" }
    (bin/"SDRconnect").write_env_script libexec/"SDRconnect", lib_env
    (bin/"NRSPAdministrator").write_env_script libexec/"NRSPAdministrator", lib_env
    (bin/"NRSPUpdater").write_env_script libexec/"NRSPUpdater", lib_env
    (bin/"RigControl").write_env_script libexec/"rigcontrol/RigControl", lib_env

    (share/"icons/hicolor/64x64/apps").install(
      libexec/"icons/64x64/sdrconnect.png",
      libexec/"icons/64x64/nrspadministrator.png",
      libexec/"icons/64x64/nrspupdater.png",
      libexec/"rigcontrol/icons/64x64/rigcontrol.png"
    )

    apps = {
      "sdrconnect"        => ["SDRconnect", "#{opt_bin}/SDRconnect"],
      "rigcontrol"        => ["RigControl", "#{opt_bin}/RigControl"],
      "nrspadministrator" => ["NRSPAdministrator", "#{opt_bin}/NRSPAdministrator"],
      "nrspupdater"       => ["NRSPUpdater", "#{opt_bin}/NRSPUpdater"],
    }

    apps.each do |id, (name, exec_path)|
      (share/"applications/#{id}.desktop").write <<~EOS
        [Desktop Entry]
        Name=#{name}
        Exec=#{exec_path}
        Icon=#{id}
        Type=Application
        Terminal=false
        Categories=Utility;HamRadio;
      EOS
    end
  end

  def post_install
    user_apps = Pathname.new(Dir.home)/".local/share/applications"
    user_icons = Pathname.new(Dir.home)/".local/share/icons/hicolor/64x64/apps"
    user_apps.mkpath
    user_icons.mkpath

    %w[sdrconnect rigcontrol nrspadministrator nrspupdater].each do |app|
      ln_sf opt_share/"applications/#{app}.desktop", user_apps/"#{app}.desktop"
      ln_sf opt_share/"icons/hicolor/64x64/apps/#{app}.png", user_icons/"#{app}.png"
    end

    system "update-desktop-database", user_apps.to_s if which("update-desktop-database")
    system "kbuildsycoca6" if which("kbuildsycoca6")
  end

  service do
    run [opt_bin/"SDRconnect", "--server"]
    keep_alive true
  end
end
