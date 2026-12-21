class BrewDesktop < Formula
  desc "Create and register .desktop launcher entries for Homebrew binaries and scripts"
  homepage "https://github.com"
  url "file:///dev/null"
  version "1.0.4"
  sha256 "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

  def install
    script = libexec/"brew-desktop.sh"
    script.write <<~'EOS'
      #!/usr/bin/env bash
      set -euo pipefail

      if [[ $# -lt 1 ]]; then
        echo "Usage: brew-desktop <AppName> [ExecCommand] [IconNameOrPath]"
        exit 1
      fi

      name="$1"
      slug="$(echo "$name" | tr '[:upper:]' '[:lower:]' | tr ' ' '-')"
      exec_path="${2:-/home/linuxbrew/.linuxbrew/bin/$1}"
      icon="${3:-utilities-terminal}"

      apps_dir="$HOME/.local/share/applications"
      mkdir -p "$apps_dir"

      cat <<EOF > "$apps_dir/${slug}.desktop"
[Desktop Entry]
Name=$name
Exec=$exec_path
Icon=$icon
Type=Application
Terminal=false
Categories=Utility;
EOF

      command -v update-desktop-database >/dev/null && update-desktop-database "$apps_dir" || true
      command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 || true
      echo "Created $apps_dir/${slug}.desktop"
    EOS

    chmod 0755, script
    (bin/"brew-desktop").write <<~EOS
      #!/bin/bash
      exec /usr/bin/env bash "#{script}" "$@"
    EOS
  end

  test do
    assert_match "Usage: brew-desktop", shell_output("#{bin}/brew-desktop", 1)
  end
end
