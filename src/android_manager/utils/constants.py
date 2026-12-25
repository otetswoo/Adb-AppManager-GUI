"""Application constants"""

APP_NAME = "Android App Manager"
APP_ID = "adb-app-manager"
ORG_NAME = "otetswoo"
APP_VERSION = "0.8.0"

# ADB constants
PM_USER = "--user"
PM_USER_ID = "0"

# System paths for app type detection
SYSTEM_PATHS = ["/system/", "/vendor/", "/product/", "/apex/", "/odm/"]

# App statuses
STATUS_ENABLED = "Enabled"
STATUS_DISABLED = "Disabled"

# App types
TYPE_USER = "User"
TYPE_SYSTEM = "System"

# Themes
THEME_DARK = "dark"
THEME_LIGHT = "light"

# Languages
LANG_AUTO = "auto"
LANG_RU = "ru"
LANG_EN = "en"
SUPPORTED_LANGUAGES = (LANG_RU, LANG_EN)

# Names used by QSettings
SETTINGS_LANGUAGE = "language"
SETTINGS_THEME = "theme"
SETTINGS_LAST_DEVICE = "last_device"

# Default ADB port for wireless debugging
DEFAULT_WIFI_PORT = 5555

# scrcpy defaults (matching the scripts previously used by the author)
DEFAULT_SCRCPY_BITRATE = "2M"
DEFAULT_SCRCPY_MAX_SIZE = 720
