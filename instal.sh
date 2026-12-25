#!/usr/bin/env bash
# Установка и обновление Android App Manager из последнего релиза GitHub.
#
# Скрипт запускается от обычного пользователя. Права администратора
# запрашиваются только для установки пакета и обновления системных кешей.

set -euo pipefail

REPO="otetswoo/Adb-AppManager-GUI"
RELEASES_URL="https://github.com/${REPO}/releases"
API_URL="https://api.github.com/repos/${REPO}/releases/latest"
APP_NAME="Android App Manager"
PACKAGE_NAME="adb-appmanager-gui"

DRY_RUN=0
TMP_DIR=""

say() {
    printf '%s\n' "$*"
}

warn() {
    printf 'Предупреждение: %s\n' "$*" >&2
}

die() {
    printf 'Ошибка: %s\n' "$*" >&2
    exit 1
}

usage() {
    cat <<EOF
Использование: bash instal.sh [--dry-run] [--help]

Устанавливает или обновляет ${APP_NAME} из последнего релиза:
${RELEASES_URL}

  -n, --dry-run  скачать последний пакет и показать, что будет установлено,
                 не изменяя систему
  -h, --help     показать эту справку

Скрипт определяет дистрибутив (DEB или RPM), скачивает подходящий пакет,
при необходимости автоматически устанавливает scrcpy и ставит пакет через
системный менеджер пакетов. После установки очищаются устаревшие и
обновляются кеши иконок GNOME/GTK, XFCE4 и KDE/Plasma.

Пример установки одной командой:
  curl -fsSL https://raw.githubusercontent.com/${REPO}/main/instal.sh | bash
EOF
}

cleanup() {
    if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
        rm -rf -- "$TMP_DIR"
    fi
}
trap cleanup EXIT

while [ "$#" -gt 0 ]; do
    case "$1" in
        -n|--dry-run)
            DRY_RUN=1
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            die "Неизвестный параметр: $1. Используйте --help."
            ;;
    esac
    shift
done

if [ "$DRY_RUN" -eq 0 ] && [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
    die "Для установки нужны права администратора. Запустите скрипт от root или установите sudo."
fi

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/adb-app-manager-install.XXXXXX")" \
    || die "Не удалось создать временный каталог."
# apt в Debian/Ubuntu может читать локальный пакет от пользователя _apt.
chmod 755 "$TMP_DIR" 2>/dev/null || true

if command -v curl >/dev/null 2>&1; then
    HAVE_CURL=1
    http_get() {
        local url="$1" dest="$2" accept="${3:-}"
        if [ "$accept" = "json" ]; then
            curl -fsSL --retry 3 --retry-delay 2 --connect-timeout 20 \
                -H "Accept: application/vnd.github+json" -o "$dest" "$url"
        else
            curl -fsSL --retry 3 --retry-delay 2 --connect-timeout 20 \
                -o "$dest" "$url"
        fi
    }
elif command -v wget >/dev/null 2>&1; then
    HAVE_CURL=0
    http_get() {
        local url="$1" dest="$2" accept="${3:-}"
        if [ "$accept" = "json" ]; then
            wget -q --tries=3 --timeout=20 \
                --header="Accept: application/vnd.github+json" -O "$dest" "$url"
        else
            wget -q --tries=3 --timeout=20 -O "$dest" "$url"
        fi
    }
else
    die "Не найдены curl или wget. Установите один из них и повторите запуск."
fi

# Определяем семейство пакетов и менеджер пакетов. На ALT Linux может быть
# установлен dpkg, поэтому сначала смотрим на идентификатор дистрибутива.
OS_ID=""
OS_LIKE=""
if [ -r /etc/os-release ]; then
    OS_ID="$(. /etc/os-release 2>/dev/null; printf '%s' "${ID:-}")"
    OS_LIKE="$(. /etc/os-release 2>/dev/null; printf '%s' "${ID_LIKE:-}")"
fi
OS_HINT="$(printf '%s %s' "$OS_ID" "$OS_LIKE" | tr '[:upper:]' '[:lower:]')"

RPM_HINT=0
DEB_HINT=0
case " ${OS_HINT} " in
    *" altlinux "*|*" alt "*|*" fedora "*|*" rhel "*|*" centos "*|*" rocky "*|*" almalinux "*|*" opensuse "*|*" suse "*|*" sles "*|*" mageia "*|*" rosa "*|*" oracle "*|*" amzn "*)
        RPM_HINT=1
        ;;
esac
case " ${OS_HINT} " in
    *" debian "*|*" ubuntu "*|*" linuxmint "*|*" mint "*|*" astra "*|*" kali "*|*" pop "*|*" elementary "*)
        DEB_HINT=1
        ;;
esac

OS_FAMILY=""
if [ "$RPM_HINT" -eq 1 ] && command -v rpm >/dev/null 2>&1; then
    OS_FAMILY="rpm"
elif [ "$DEB_HINT" -eq 1 ] \
    && command -v dpkg >/dev/null 2>&1 \
    && command -v apt-get >/dev/null 2>&1; then
    OS_FAMILY="deb"
elif [ -f /etc/debian_version ] \
    && command -v dpkg >/dev/null 2>&1 \
    && command -v apt-get >/dev/null 2>&1; then
    OS_FAMILY="deb"
elif command -v rpm >/dev/null 2>&1; then
    OS_FAMILY="rpm"
elif command -v dpkg >/dev/null 2>&1 && command -v apt-get >/dev/null 2>&1; then
    OS_FAMILY="deb"
else
    die "Не удалось определить дистрибутив: нужны dpkg/apt-get (Debian, Ubuntu) или rpm (ALT Linux, Fedora, openSUSE)."
fi

PKG_MANAGER=""
HOST_ARCH=""
if [ "$OS_FAMILY" = "deb" ]; then
    PKG_MANAGER="apt-get"
    HOST_ARCH="$(dpkg --print-architecture 2>/dev/null || true)"
else
    HOST_ARCH="$(rpm --eval '%{_arch}' 2>/dev/null | tr -d '[:space:]' || true)"
    if command -v apt-get >/dev/null 2>&1; then
        PKG_MANAGER="apt-get"      # ALT Linux
    elif command -v dnf >/dev/null 2>&1; then
        PKG_MANAGER="dnf"
    elif command -v yum >/dev/null 2>&1; then
        PKG_MANAGER="yum"
    elif command -v zypper >/dev/null 2>&1; then
        PKG_MANAGER="zypper"
    else
        die "Обнаружена RPM-система, но не найден поддерживаемый менеджер пакетов (apt-get, dnf, yum или zypper)."
    fi
fi

RELEASE_JSON="$TMP_DIR/release.json"
ASSETS_FILE="$TMP_DIR/assets.txt"
: > "$ASSETS_FILE"
RELEASE_TAG=""

fetch_release_from_api() {
    if ! http_get "$API_URL" "$RELEASE_JSON" json; then
        return 1
    fi
    RELEASE_TAG="$(sed -n 's/.*"tag_name"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' \
        "$RELEASE_JSON" | head -n 1)"
    [ -n "$RELEASE_TAG" ] || return 1
    grep -oE 'https://[^"]+\.(deb|rpm)' "$RELEASE_JSON" \
        | grep -vE '\.src\.rpm$' > "$ASSETS_FILE" || true
    [ -s "$ASSETS_FILE" ]
}

# Резервный вариант на случай недоступности или лимита GitHub API.
fetch_release_from_html() {
    local tag_url tag page href
    [ "$HAVE_CURL" -eq 1 ] || return 1

    tag_url="$(curl -fsSLI --retry 2 --connect-timeout 20 -o /dev/null \
        -w '%{url_effective}' "https://github.com/${REPO}/releases/latest" \
        2>/dev/null || true)"
    tag="${tag_url##*/}"
    case "$tag" in
        ""|latest|releases|tag) return 1 ;;
    esac

    page="$TMP_DIR/expanded_assets.html"
    if ! http_get "https://github.com/${REPO}/releases/expanded_assets/${tag}" "$page"; then
        return 1
    fi

    RELEASE_TAG="$tag"
    grep -oE 'href="[^"]*\.(deb|rpm)"' "$page" \
        | sed -E 's/^href="//; s/"$//' \
        | sed 's/&amp;/\&/g' \
        | while IFS= read -r href; do
            case "$href" in
                http://*|https://*)
                    printf '%s\n' "$href"
                    ;;
                /*)
                    printf 'https://github.com%s\n' "$href"
                    ;;
                *)
                    printf 'https://github.com/%s\n' "$href"
                    ;;
            esac
        done \
        | grep -vE '\.src\.rpm$' > "$ASSETS_FILE" || true
    [ -s "$ASSETS_FILE" ]
}

say "Получение сведений о последнем релизе..."
if ! fetch_release_from_api; then
    warn "GitHub API недоступен, определяю релиз по странице загрузок."
    if ! fetch_release_from_html; then
        die "Не удалось получить сведения о последнем релизе. Проверьте подключение к интернету или скачайте пакет вручную: ${RELEASES_URL}"
    fi
fi

pick_asset() {
    local ext="$1" arch="$2"
    local candidates=()
    local url name

    while IFS= read -r url; do
        case "$url" in
            *".${ext}") candidates+=("$url") ;;
        esac
    done < "$ASSETS_FILE"

    [ "${#candidates[@]}" -gt 0 ] || return 1

    # 1. Пакет для архитектуры хоста: _amd64.deb, _x86_64.rpm и т. п.
    if [ -n "$arch" ]; then
        for url in "${candidates[@]}"; do
            name="${url##*/}"
            case "$name" in
                *"_${arch}.${ext}"|*"-${arch}.${ext}")
                    printf '%s\n' "$url"
                    return 0
                    ;;
            esac
        done
    fi

    # 2. Архитектурно-независимый пакет: _all.deb или _noarch.rpm.
    for url in "${candidates[@]}"; do
        name="${url##*/}"
        case "$name" in
            *"_all.${ext}"|*"-all.${ext}"|*"_noarch.${ext}"|*"-noarch.${ext}")
                printf '%s\n' "$url"
                return 0
                ;;
        esac
    done

    # 3. Единственный или первый подходящий ассет.
    printf '%s\n' "${candidates[0]}"
}

ASSET_URL="$(pick_asset "$OS_FAMILY" "$HOST_ARCH")" \
    || die "В релизе ${RELEASE_TAG} не найден пакет .${OS_FAMILY} для этой системы. Доступные файлы: ${RELEASES_URL}"
ASSET_NAME="${ASSET_URL##*/}"
ASSET_PATH="$TMP_DIR/$ASSET_NAME"

say "Релиз: ${RELEASE_TAG}"
say "Пакет: ${ASSET_NAME}"
say "Скачивание: ${ASSET_URL}"
if ! http_get "$ASSET_URL" "$ASSET_PATH"; then
    die "Не удалось скачать пакет. Проверьте подключение к интернету или скачайте его вручную: ${RELEASES_URL}"
fi
[ -s "$ASSET_PATH" ] || die "Скачанный файл пуст: ${ASSET_NAME}"
if command -v sha256sum >/dev/null 2>&1; then
    say "SHA-256: $(sha256sum "$ASSET_PATH" | awk '{print $1}')"
fi

get_installed_version() {
    case "$OS_FAMILY" in
        deb)
            local status
            status="$(dpkg-query -W -f='${Status}\n' "$PACKAGE_NAME" 2>/dev/null || true)"
            [ "$status" = "install ok installed" ] || return 0
            dpkg-query -W -f='${Version}\n' "$PACKAGE_NAME" 2>/dev/null | head -n 1 || true
            ;;
        rpm)
            if rpm -q "$PACKAGE_NAME" >/dev/null 2>&1; then
                rpm -q --qf '%{VERSION}-%{RELEASE}\n' "$PACKAGE_NAME" 2>/dev/null | head -n 1 || true
            fi
            ;;
    esac
}

get_package_file_version() {
    case "$OS_FAMILY" in
        deb)
            dpkg-deb -f "$1" Version 2>/dev/null || true
            ;;
        rpm)
            rpm -qp --qf '%{VERSION}-%{RELEASE}\n' "$1" 2>/dev/null | head -n 1 || true
            ;;
    esac
}

compare_versions() {
    local first="$1"
    local second="$2"
    if [ "$first" = "$second" ]; then
        printf '0'
        return 0
    fi
    if [ "$(printf '%s\n%s\n' "$first" "$second" | sort -V | head -n 1)" = "$first" ]; then
        printf '%s' "-1"
    else
        printf '%s' "1"
    fi
}

PACKAGE_VERSION="$(get_package_file_version "$ASSET_PATH")"
[ -n "$PACKAGE_VERSION" ] \
    || die "Не удалось определить версию пакета ${ASSET_NAME}. Файл повреждён или имеет неожиданный формат."
INSTALLED_VERSION="$(get_installed_version)"

say "Версия в пакете: ${PACKAGE_VERSION}"
if [ -n "$INSTALLED_VERSION" ]; then
    say "Установленная версия: ${INSTALLED_VERSION}"
else
    say "Установленная версия: не найдена"
fi
if command -v scrcpy >/dev/null 2>&1; then
    say "scrcpy: установлен"
else
    say "scrcpy: не найден (будет установлен автоматически при установке)"
fi

NEED_INSTALL=1
INSTALLED_IS_NEWER=0
if [ -n "$INSTALLED_VERSION" ]; then
    case "$(compare_versions "$INSTALLED_VERSION" "$PACKAGE_VERSION")" in
        0)
            NEED_INSTALL=0
            say "Версия ${INSTALLED_VERSION} уже установлена."
            ;;
        1)
            INSTALLED_IS_NEWER=1
            say "Установленная версия ${INSTALLED_VERSION} новее пакета ${PACKAGE_VERSION}; будет выполнена замена на версию из релиза."
            ;;
    esac
fi

if [ "$DRY_RUN" -eq 1 ]; then
    if [ "$NEED_INSTALL" -eq 0 ]; then
        say "Режим --dry-run: обновление не требуется, установка не выполнялась."
    elif [ "$INSTALLED_IS_NEWER" -eq 1 ]; then
        say "Режим --dry-run: пакет ${ASSET_NAME} скачан; будет замена ${INSTALLED_VERSION} → ${PACKAGE_VERSION}, установка не выполнялась."
    elif [ -n "$INSTALLED_VERSION" ]; then
        say "Режим --dry-run: пакет ${ASSET_NAME} скачан; будет обновление ${INSTALLED_VERSION} → ${PACKAGE_VERSION}, установка не выполнялась."
    else
        say "Режим --dry-run: пакет ${ASSET_NAME} скачан; будет установлена версия ${PACKAGE_VERSION}, установка не выполнялась."
    fi
    exit 0
fi

run_root() {
    if [ "$(id -u)" -eq 0 ]; then
        "$@"
    else
        sudo "$@"
    fi
}

ensure_scrcpy() {
    if command -v scrcpy >/dev/null 2>&1; then
        return 0
    fi
    say "Установка scrcpy (трансляция экрана)..."
    local rc=0
    case "$PKG_MANAGER" in
        apt-get)
            run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y scrcpy || rc=$?
            ;;
        dnf)
            run_root dnf install -y scrcpy || rc=$?
            ;;
        yum)
            run_root yum install -y scrcpy || rc=$?
            ;;
        zypper)
            run_root zypper --non-interactive install scrcpy || rc=$?
            ;;
        *)
            rc=1
            ;;
    esac
    if [ "$rc" -ne 0 ] || ! command -v scrcpy >/dev/null 2>&1; then
        die "Не удалось установить scrcpy. Установите пакет scrcpy вручную и повторите запуск: ${RELEASES_URL}"
    fi
    say "scrcpy установлен."
}

install_package() {
    local file="$1"
    case "${OS_FAMILY}:${PKG_MANAGER}" in
        deb:apt-get|rpm:apt-get)
            local -a apt_cmd=(install -y)
            if [ "$INSTALLED_IS_NEWER" -eq 1 ]; then
                apt_cmd+=(-o APT::Get::allow-downgrade=true)
            fi
            apt_cmd+=(-- "$file")
            run_root env DEBIAN_FRONTEND=noninteractive apt-get "${apt_cmd[@]}"
            ;;
        rpm:dnf)
            if [ "$INSTALLED_IS_NEWER" -eq 1 ]; then
                run_root dnf downgrade -y "$file"
            elif [ -n "$INSTALLED_VERSION" ]; then
                run_root dnf upgrade -y "$file"
            else
                run_root dnf install -y "$file"
            fi
            ;;
        rpm:yum)
            if [ "$INSTALLED_IS_NEWER" -eq 1 ]; then
                run_root yum downgrade -y "$file"
            elif [ -n "$INSTALLED_VERSION" ]; then
                run_root yum update -y "$file"
            else
                run_root yum install -y "$file"
            fi
            ;;
        rpm:zypper)
            run_root zypper --non-interactive install --force-resolution "$file"
            ;;
        *)
            die "Неподдерживаемая комбинация: ${OS_FAMILY}/${PKG_MANAGER}"
            ;;
    esac
}

install_package_forced() {
    local file="$1"
    say "Повторная установка пакета напрямую..."
    case "${OS_FAMILY}:${PKG_MANAGER}" in
        deb:apt-get)
            run_root dpkg -i "$file" || true
            run_root env DEBIAN_FRONTEND=noninteractive apt-get -f install -y
            ;;
        rpm:apt-get|rpm:dnf|rpm:yum|rpm:zypper)
            run_root rpm -Uvh --replacepkgs --oldpackage "$file"
            ;;
        *)
            return 1
            ;;
    esac
}

ensure_scrcpy

if [ "$NEED_INSTALL" -eq 1 ]; then
    say "Установка пакета (может потребоваться пароль администратора)..."
    INSTALL_OK=0
    if install_package "$ASSET_PATH"; then
        INSTALL_OK=1
    else
        warn "Менеджер пакетов завершился с ошибкой."
    fi

    INSTALLED_AFTER="$(get_installed_version)"
    if [ "$INSTALLED_AFTER" != "$PACKAGE_VERSION" ]; then
        warn "Ожидалась версия ${PACKAGE_VERSION}, но установлена ${INSTALLED_AFTER:-не найдена}."
        if install_package_forced "$ASSET_PATH"; then
            INSTALL_OK=1
        else
            warn "Прямая установка пакета также завершилась с ошибкой."
        fi
        INSTALLED_AFTER="$(get_installed_version)"
    fi

    if [ "$INSTALLED_AFTER" != "$PACKAGE_VERSION" ]; then
        die "Обновление не выполнено: установлена версия ${INSTALLED_AFTER:-не найдена}, ожидалась ${PACKAGE_VERSION}. Проверьте сообщения менеджера пакетов выше или установите пакет вручную: ${RELEASES_URL}"
    fi
    if [ "$INSTALL_OK" -eq 0 ]; then
        warn "Менеджер пакетов завершился с ошибкой, но версия ${INSTALLED_AFTER} установлена."
    fi
    say "Пакет установлен или обновлён: ${INSTALLED_VERSION:-не было} → ${INSTALLED_AFTER}."
else
    say "Обновление пакета не требуется."
fi

# Пользователь, для которого нужно обновить пользовательские кеши. Если скрипт
# запущен через sudo или su, берём исходного пользователя, а не root.
if [ "$(id -u)" -eq 0 ]; then
    TARGET_USER="${SUDO_USER:-$(logname 2>/dev/null || true)}"
    case "$TARGET_USER" in
        ""|root) TARGET_USER="root" ;;
    esac
else
    TARGET_USER="$(id -un)"
fi
TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || true)"
[ -n "$TARGET_HOME" ] || TARGET_HOME="${HOME:-}"
TARGET_UID="$(id -u "$TARGET_USER" 2>/dev/null || id -u)"

DESKTOP_LC="$(printf '%s %s %s' \
    "${XDG_CURRENT_DESKTOP:-}" "${DESKTOP_SESSION:-}" "${GDMSESSION:-}" \
    | tr '[:upper:]' '[:lower:]')"

run_as_user() {
    if [ "$(id -u)" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
        if command -v runuser >/dev/null 2>&1; then
            runuser -u "$TARGET_USER" -- env \
                HOME="$TARGET_HOME" \
                XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/${TARGET_UID}}" \
                "$@"
        elif command -v sudo >/dev/null 2>&1; then
            sudo -u "$TARGET_USER" -- env \
                HOME="$TARGET_HOME" \
                XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/${TARGET_UID}}" \
                "$@"
        else
            return 1
        fi
    else
        "$@"
    fi
}

refresh_system_icon_cache() {
    local icons_dir="/usr/share/icons/hicolor"
    local apps_dir="/usr/share/applications"

    if [ -d "$icons_dir" ]; then
        run_root rm -f "$icons_dir/icon-theme.cache" >/dev/null 2>&1 || true
        if command -v gtk-update-icon-cache >/dev/null 2>&1; then
            run_root gtk-update-icon-cache -f -t "$icons_dir" >/dev/null 2>&1 || true
        fi
        if command -v gtk4-update-icon-cache >/dev/null 2>&1; then
            run_root gtk4-update-icon-cache -f -t "$icons_dir" >/dev/null 2>&1 || true
        fi
        if command -v xdg-icon-resource >/dev/null 2>&1; then
            run_root xdg-icon-resource forceupdate --theme hicolor >/dev/null 2>&1 || true
        fi
    fi

    if [ -d "$apps_dir" ] && command -v update-desktop-database >/dev/null 2>&1; then
        run_root update-desktop-database "$apps_dir" >/dev/null 2>&1 || true
    fi
}

refresh_user_icon_cache() {
    local cache_dir="${XDG_CACHE_HOME:-$TARGET_HOME/.cache}"
    local data_dir="${XDG_DATA_HOME:-$TARGET_HOME/.local/share}"
    local user_icons="$data_dir/icons/hicolor"
    local user_apps="$data_dir/applications"

    # Устаревшие пользовательские кеши GTK и KDE.
    run_as_user rm -f \
        "$cache_dir/icon-cache.kcache" \
        "$cache_dir/gtk-3.0/icon_cache" \
        "$cache_dir/gtk-4.0/icon_cache" \
        >/dev/null 2>&1 || true

    if [ -d "$user_icons" ]; then
        run_as_user rm -f "$user_icons/icon-theme.cache" >/dev/null 2>&1 || true
        if command -v gtk-update-icon-cache >/dev/null 2>&1; then
            run_as_user gtk-update-icon-cache -f -t "$user_icons" >/dev/null 2>&1 || true
        fi
        if command -v gtk4-update-icon-cache >/dev/null 2>&1; then
            run_as_user gtk4-update-icon-cache -f -t "$user_icons" >/dev/null 2>&1 || true
        fi
    fi

    if [ -d "$user_apps" ] && command -v update-desktop-database >/dev/null 2>&1; then
        run_as_user update-desktop-database "$user_apps" >/dev/null 2>&1 || true
    fi

    # KDE/Plasma: пересборка базы ярлыков и меню приложений.
    if command -v kbuildsycoca6 >/dev/null 2>&1; then
        run_as_user kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
    elif command -v kbuildsycoca5 >/dev/null 2>&1; then
        run_as_user kbuildsycoca5 --noincremental >/dev/null 2>&1 || true
    fi

    # XFCE4: перечитать ярлыки рабочего стола, если сессия XFCE активна.
    case "$DESKTOP_LC" in
        *xfce*)
            if command -v xfdesktop >/dev/null 2>&1; then
                run_as_user xfdesktop --reload >/dev/null 2>&1 || true
            fi
            ;;
    esac
}

say "Очистка и обновление кешей иконок (GNOME/GTK, XFCE4, KDE)..."
refresh_system_icon_cache
refresh_user_icon_cache
say "Кеши иконок обновлены."

say ""
say "Готово: ${APP_NAME} установлен или обновлён."
say "Если приложение было запущено, перезапустите его."
say "Если иконка в меню всё ещё старая, выйдите из сеанса и войдите снова."
