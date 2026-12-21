class BrewDesktop < Formula
  desc "Create, export, and remove .desktop launcher entries for Homebrew binaries and scripts"
  homepage "https://github.com"
  url "file:///dev/null"
  version "1.3.0"
  sha256 "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

  def install
    (libexec/"brew-desktop").write <<~'EOS'
      #!/usr/bin/env bash
      set -euo pipefail

      BREW_PREFIX="/home/linuxbrew/.linuxbrew"
      APPS_DIR="$HOME/.local/share/applications"
      ICONS_DIR="$HOME/.local/share/icons/hicolor/64x64/apps"

      usage() {
        cat <<EOF
Usage:
  brew-desktop --list                                      Interactively select & export packaged .desktop files
  brew-desktop --remove                                    Interactively select & remove exported .desktop files
  brew-desktop --export <name.desktop>                     Link an existing Homebrew .desktop file directly
  brew-desktop <AppName> [ExecCommand] [IconNameOrPath]    Create a custom .desktop entry
EOF
      }

      refresh_desktop() {
        command -v update-desktop-database >/dev/null && update-desktop-database "$APPS_DIR" || true
        command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 || true
      }

      export_desktop_file() {
        local base="$1"
        local target="$BREW_PREFIX/share/applications/$base"
        if [[ ! -f "$target" ]]; then
          echo "Error: $target not found"
          return 1
        fi
        mkdir -p "$APPS_DIR" "$ICONS_DIR"
        ln -sf "$target" "$APPS_DIR/$base"

        local icon_name="${base%.desktop}.png"
        if [[ -f "$BREW_PREFIX/share/icons/hicolor/64x64/apps/$icon_name" ]]; then
          ln -sf "$BREW_PREFIX/share/icons/hicolor/64x64/apps/$icon_name" "$ICONS_DIR/$icon_name"
        fi
        echo "Exported $base -> $APPS_DIR/$base"
      }

      remove_desktop_file() {
        local base="$1"
        local target="$APPS_DIR/$base"
        if [[ -L "$target" || -f "$target" ]]; then
          rm -f "$target"
          local icon_link="$ICONS_DIR/${base%.desktop}.png"
          [[ -L "$icon_link" ]] && rm -f "$icon_link"
          echo "Removed $target"
        else
          echo "Not found: $target"
        fi
      }

      if [[ $# -lt 1 ]]; then
        usage
        exit 1
      fi

      case "$1" in
        -l|--list)
          shopt -s nullglob
          files=("$BREW_PREFIX/share/applications/"*.desktop)
          shopt -u nullglob

          if [[ ${#files[@]} -eq 0 ]]; then
            echo "No packaged .desktop files found in $BREW_PREFIX/share/applications/"
            exit 0
          fi

          echo "Packaged .desktop files in Homebrew:"
          for i in "${!files[@]}"; do
            base="$(basename "${files[$i]}")"
            status="[not exported]"
            [[ -e "$APPS_DIR/$base" ]] && status="[exported]"
            printf "  %2d) %-30s %s\n" "$((i + 1))" "$base" "$status"
          done

          echo ""
          read -r -p "Enter number(s) to export (e.g. 1 or 1 3, 'all', or Enter to cancel): " selection

          if [[ -z "$selection" ]]; then
            echo "Cancelled."
            exit 0
          fi

          if [[ "$selection" == "all" ]]; then
            for f in "${files[@]}"; do
              export_desktop_file "$(basename "$f")"
            done
          else
            for num in $selection; do
              if [[ "$num" =~ ^[0-9]+$ ]] && (( num >= 1 && num <= ${#files[@]} )); then
                export_desktop_file "$(basename "${files[$((num - 1))]}")"
              else
                echo "Skipping invalid selection: $num"
              fi
            done
          fi

          refresh_desktop
          exit 0
          ;;

        -r|--remove)
          shopt -s nullglob
          files=("$APPS_DIR/"*.desktop)
          shopt -u nullglob

          if [[ ${#files[@]} -eq 0 ]]; then
            echo "No .desktop files found in $APPS_DIR/"
            exit 0
          fi

          echo "Exported / local .desktop files:"
          for i in "${!files[@]}"; do
            base="$(basename "${files[$i]}")"
            origin="[custom]"
            [[ -L "${files[$i]}" ]] && origin="[homebrew symlink]"
            printf "  %2d) %-30s %s\n" "$((i + 1))" "$base" "$origin"
          done

          echo ""
          read -r -p "Enter number(s) to remove (e.g. 1 or 1 3, 'all', or Enter to cancel): " selection

          if [[ -z "$selection" ]]; then
            echo "Cancelled."
            exit 0
          fi

          if [[ "$selection" == "all" ]]; then
            for f in "${files[@]}"; do
              remove_desktop_file "$(basename "$f")"
            done
          else
            for num in $selection; do
              if [[ "$num" =~ ^[0-9]+$ ]] && (( num >= 1 && num <= ${#files[@]} )); then
                remove_desktop_file "$(basename "${files[$((num - 1))]}")"
              else
                echo "Skipping invalid selection: $num"
              fi
            done
          fi

          refresh_desktop
          exit 0
          ;;

        -e|--export)
          if [[ $# -lt 2 ]]; then
            echo "Error: specify a .desktop filename (e.g., sdrconnect.desktop)"
            exit 1
          fi
          export_desktop_file "$2"
          refresh_desktop
          exit 0
          ;;
      esac

      name="$1"
      slug="$(echo "$name" | tr '[:upper:]' '[:lower:]' | tr ' ' '-')"
      exec_path="${2:-$BREW_PREFIX/bin/$1}"
      icon="${3:-utilities-terminal}"

      mkdir -p "$APPS_DIR"

      cat <<EOF > "$APPS_DIR/${slug}.desktop"
[Desktop Entry]
Name=$name
Exec=$exec_path
Icon=$icon
Type=Application
Terminal=false
Categories=Utility;
EOF

      refresh_desktop
      echo "Created $APPS_DIR/${slug}.desktop"
    EOS

    chmod 0755, libexec/"brew-desktop"
    bin.write_exec_script libexec/"brew-desktop"
  end

  test do
    assert_match "Usage:", shell_output("#{bin}/brew-desktop", 1)
  end
end
