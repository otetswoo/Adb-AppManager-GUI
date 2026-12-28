"""Internationalization strings (Russian and English)."""

from .constants import LANG_RU, LANG_EN

STRINGS = {
    LANG_RU: {
        "app_title": "Android App Manager",
        "app_subtitle": "Управление Android-устройством через ADB",
        "window_title": "Android App Manager",
        # Theme / language
        "theme_dark": "Тёмная тема",
        "theme_light": "Светлая тема",
        "lang_auto": "Язык: авто",
        "lang_en": "English",
        "lang_ru": "Русский",
        # Generic
        "stat_en": "Включено",
        "stat_dis": "Отключено",
        "type_all": "Все типы",
        "type_user": "Пользовательские",
        "type_sys": "Системные",
        "status_all": "Все статусы",
        "ready": "Готово",
        "btn_ok": "OK",
        "btn_cancel": "Отмена",
        "btn_close": "Закрыть",
        "btn_refresh": "Обновить",
        "window_minimize": "Свернуть",
        "window_maximize": "Развернуть",
        "window_restore": "Восстановить",
        "window_close": "Закрыть",
        "err_no_dev": "Сначала выберите устройство",
        "err_no_selection": "Отметьте хотя бы один пакет",
        "err_adb_missing": "ADB не найден. Установите пакет android-tools (adb).",
        "err_cmd": "Ошибка выполнения команды:\n{}",
        "batch_running": "Обработка {} из {}: {}",
        "batch_done": "Готово: успешно {}, с ошибками {}",
        "batch_done_failures": "Не удалось обработать {n} пакетов:\n\n{items}",
        # Home: devices screen
        "home_title": "Устройства",
        "home_subtitle": (
            "Выберите устройство, чтобы транслировать экран, "
            "управлять приложениями или файлами"
        ),
        "home_usb_hint_title": "Подключение устройства",
        "home_usb_hint": (
            "Включите режим разработчика: в «Настройках» откройте «О телефоне» "
            "и 7 раз нажмите на «Номер сборки». Затем в разделе "
            "«Для разработчиков» включите «Отладка по USB» и подтвердите запрос "
            "на экране телефона."
        ),
        "btn_refresh_devices": "Обновить",
        "wifi_label": "Wi-Fi",
        "wifi_connect_ph": "IP-адрес:порт, например 192.168.1.50:5555",
        "btn_connect": "Подключить",
        "btn_discover_devices": "Найти в сети",
        "discover_tip": (
            "Ищет устройства с включённой отладкой по Wi-Fi (mDNS) "
            "и устройства ADB по TCP/IP на порту 5555 в локальной сети"
        ),
        "discover_scanning": "Поиск устройств в сети…",
        "discover_title": "Найденные устройства",
        "discover_found": "Найдено устройств: {}",
        "discover_none": (
            "Устройства в сети не найдены. Проверьте подключение к Wi-Fi "
            "или введите IP-адрес вручную."
        ),
        "discover_failed": "Не удалось выполнить поиск устройств: {}",
        "no_devices_title": "Нет подключённых устройств",
        "no_devices_hint": (
            "Подключите устройство по USB с включённой отладкой по USB "
            "или подключитесь по Wi-Fi. Подтвердите запрос авторизации "
            "на экране телефона."
        ),
        "device_card_unknown": "Android-устройство",
        "badge_usb": "USB",
        "badge_wifi": "Wi-Fi",
        "devices_loaded": "Найдено устройств: {}",
        "devices_scanning": "Поиск устройств…",
        "wifi_connect_ok": "Подключено: {}",
        "wifi_connect_fail": "Не удалось подключиться: {}",
        "wifi_connecting": "Подключение к {}…",
        "device_open_hint": "Открыть",
        # Device hub screen
        "btn_back_devices": "← Устройства",
        "btn_back_device": "← Меню устройства",
        "hub_subtitle": "Выберите действие",
        "hub_apps_title": "Приложения",
        "hub_apps_desc": (
            "Список пакетов, поиск и фильтры, включение и отключение, "
            "удаление, установка и экспорт APK, пакетные операции."
        ),
        "hub_files_title": "Файлы",
        "hub_files_desc": (
            "Просмотр файлов устройства, скачивание и загрузка на ПК, "
            "создание папок, переименование и удаление."
        ),
        "hub_mirror_title": "Экран устройства",
        "hub_mirror_desc": "Трансляция экрана через scrcpy в отдельном окне.",
        "hub_info_loading": "Чтение сведений об устройстве…",
        # Apps page
        "apps_page_title": "Приложения",
        "apps_tab_installed": "Установленные",
        "apps_tab_recommended": "Рекомендуемое",
        "recommended_title": "Рекомендуемое",
        "recommended_subtitle": (
            "Полезные приложения: нажмите на кнопку, чтобы скачать "
            "и установить его на подключённое устройство."
        ),
        "recommended_category_phone": "Смартфон",
        "recommended_category_tv": "TV",
        "recommended_confirm_title": "Установка приложения",
        "recommended_confirm_text": "Скачать и установить «{0}» на устройство {1}?",
        "recommended_stage_resolve": "Получение ссылки на {0}…",
        "recommended_stage_download": "Загрузка {0}…",
        "recommended_stage_download_progress": "Загрузка {0}… {1}%",
        "recommended_stage_install": "Установка {0}…",
        "recommended_installed": "Установлено: {0}",
        "recommended_installed_msg": "Приложение «{0}» установлено.",
        "recommended_failed": "Не удалось установить «{0}»: {1}",
        "recommended_done_title": "Готово",
        "recommended_error_title": "Ошибка установки",
        "recommended_no_device": "Устройство не выбрано",
        "search_ph": "Поиск по названию или пакету…",
        "loading_pkgs": "Загрузка приложений…",
        "loaded_count": "Загружено приложений: {}",
        "no_info": "Для этого пакета нет данных в списках UAD",
        "info_hint": "Выберите приложение в списке, чтобы увидеть подробности",
        "col_app": "Приложение",
        "col_package": "Пакет",
        "col_status": "Статус",
        "col_type": "Тип",
        "select_all_visible": "Выбрать все",
        "clear_selection": "Снять выделение",
        "selected_count": "Выбрано: {}",
        "btn_refresh_apps": "Обновить список",
        "btn_update_uad": "Обновить базу UAD",
        "btn_update_uad_tip": "Скачать актуальный список UAD из первоисточника",
        "uad_updating": "Обновление базы UAD…",
        "uad_updated": "База UAD обновлена: {} записей",
        "uad_update_failed": "Не удалось обновить базу UAD:\n{}",
        "btn_install_apk": "Установить APK",
        "btn_export_apk": "Экспорт APK",
        "btn_export_list": "Экспорт списка",
        "export_list_dialog_title": "Сохранить список приложений",
        "export_list_filter": "Markdown (*.md);;JSON (*.json);;CSV (*.csv);;Текст (*.txt)",
        "export_list_ok": "Список приложений сохранён: {}",
        "export_list_err": "Не удалось сохранить список: {}",
        "export_list_empty": "Нет загруженных приложений для экспорта",
        "btn_enable": "Включить",
        "btn_disable": "Отключить",
        "btn_uninstall": "Удалить",
        "btn_enable_n": "Включить ({})",
        "btn_disable_n": "Отключить ({})",
        "btn_uninstall_n": "Удалить ({})",
        "batch_btn": "Список пакетов…",
        "batch_btn_tip": (
            "Вставьте имена пакетов текстом — найденные отметятся "
            "в общем списке для отключения или удаления"
        ),
        "batch_title": "Пакеты из текста",
        "batch_hint": (
            "Вставьте имена пакетов — по одному на строке, через запятую "
            "или через пробел. Найденные пакеты будут отмечены "
            "в общем списке."
        ),
        "batch_placeholder": "com.example.app\ncom.vendor.service",
        "batch_summary": "Найдено на устройстве: {} · не найдено: {}",
        "batch_unknown": "Не найдено: {}",
        "batch_none": "Ни одного пакета из списка не найдено",
        "batch_mark": "Отметить в списке",
        "batch_disable": "Отключить",
        "batch_uninstall": "Удалить",
        "batch_marked": "Отмечено в списке: {}",
        "labels_progress": "Загрузка имён приложений: {} из {}",
        "copy_pkg": "Копировать имя пакета",
        "toggle_check": "Отметить / снять отметку",
        "info_title": "Сведения о пакете",
        "info_status": "Статус",
        "info_type": "Тип",
        "info_path": "Путь",
        "info_uad_list": "Список UAD",
        "info_uad_removal": "Рекомендация",
        "info_uad_description": "Описание",
        "install_dialog_title": "Выберите APK-файл",
        "install_dialog_filter": "APK-файлы (*.apk)",
        "install_ok": "APK установлен",
        "install_err": "Ошибка установки APK:\n{}",
        "export_dialog_title": "Сохранить APK",
        "export_ok": "APK экспортирован в {}",
        "export_err": "Ошибка экспорта APK: {}",
        "export_select_one": "Для экспорта выберите ровно один пакет",
        "confirm_uninstall_title": "Удаление приложений",
        "confirm_uninstall_body": "Удалить выбранные пакеты ({})?\n\n{}",
        "confirm_uninstall_more": "…и ещё {}",
        "confirm_sys": (
            "Среди выбранных есть системные приложения. Это может нарушить "
            "работу устройства. Продолжить?"
        ),
        # Files page
        "files_page_title": "Файлы",
        "files_roots_label": "Переход",
        "col_name": "Имя",
        "col_kind": "Тип",
        "col_size": "Размер",
        "col_modified": "Дата изменения",
        "kind_dir": "Папка",
        "kind_file": "Файл",
        "btn_preview": "Просмотр",
        "btn_up": "Вверх",
        "btn_pull": "Сохранить на ПК",
        "btn_push": "Скопировать на устройство",
        "btn_mkdir": "Новая папка",
        "btn_rename": "Переименовать",
        "btn_delete": "Удалить",
        "files_loading": "Получение списка файлов…",
        "files_loaded": "Элементов: {}",
        "files_empty": "Папка пуста",
        "files_confirm_delete_title": "Удалить с устройства?",
        "files_confirm_delete_body": "Выбрано элементов: {}. Удалить их с устройства?\n\n{}",
        "files_confirm_delete_folders_note": "Папки будут удалены вместе с содержимым.",
        "files_mkdir_title": "Новая папка",
        "files_mkdir_prompt": "Имя новой папки:",
        "files_rename_title": "Переименовать",
        "files_rename_prompt": "Новое имя:",
        "files_invalid_name": (
            "Недопустимое имя: нельзя использовать символ «/», "
            "а также имена «.» и «..»."
        ),
        "files_name_required": "Введите имя",
        "files_push_title": "Выберите файлы для загрузки",
        "files_push_filter": "Все файлы (*)",
        "files_pull_dir_title": "Выберите папку для сохранения",
        "files_pull_save_title": "Сохранить файл на ПК",
        "files_done": "Готово: успешно {}, с ошибками {}",
        "files_no_selection": "Выберите файл или папку",
        "files_path_label": "Путь",
        "files_pull_ok": "Скачано: {}",
        "files_upload_ok": "Загружено файлов: {}",
        "files_deleted": "Удалено: {}",
        "files_preview_one": "Выберите один файл для просмотра",
        "preview_loading": "Загрузка файла для просмотра…",
        "preview_title": "Предпросмотр: {}",
        "preview_unavailable": "Предпросмотр этого файла недоступен",
        "preview_open_external": "Открыть во внешнем приложении",
        "preview_play": "Воспроизвести",
        "preview_pause": "Пауза",
        "preview_text_truncated": "Показан только первый фрагмент файла.",
        "preview_image_error": "Не удалось открыть изображение",
        "preview_media_error": "Не удалось открыть файл встроенным проигрывателем",
        "preview_no_player": (
            "Встроенный проигрыватель недоступен — "
            "откройте файл во внешнем приложении."
        ),
        "preview_failed": "Не удалось получить файл для просмотра",
        # Screen mirroring
        "mirror_options_title": "Параметры трансляции",
        "mirror_settings_tooltip": "Настройки трансляции",
        "mirror_opt_screen_off": "Выключать экран телефона",
        "mirror_opt_stay_awake": "Не давать устройству засыпать",
        "mirror_opt_audio": "Передавать звук устройства",
        "mirror_opt_touches": "Показывать касания",
        "mirror_opt_auto_quality": "Качество по соединению (авто)",
        "mirror_auto_quality_hint": "Авто: {} → {}p, битрейт {}",
        "mirror_bitrate": "Битрейт видео",
        "mirror_max_size": "Максимальный размер",
        "mirror_native_size": "Как на устройстве",
        "mirror_keyboard_mode_label": "Клавиатура",
        "mirror_keyboard_uhid": "Физическая (UHID)",
        "mirror_keyboard_sdk": "Текстовая (SDK)",
        "mirror_keyboard_hint": (
            "UHID передаёт физические клавиши: раскладка выбирается "
            "на устройстве. Добавьте русскую и английскую раскладки "
            "в настройках физической клавиатуры; кнопка «Переключить "
            "раскладку» отправляет Ctrl+Space на устройство."
        ),
        "mirror_btn_keyboard_settings": "Настройки клавиатуры",
        "mirror_btn_switch_layout": "Переключить раскладку",
        "mirror_keyboard_settings_opened": "Открыты настройки физической клавиатуры на устройстве",
        "mirror_keyboard_settings_failed": "Не удалось открыть настройки клавиатуры: {}",
        "mirror_keyboard_switch_ok": "Раскладка клавиатуры на устройстве переключена",
        "mirror_keyboard_switch_failed": "Не удалось переключить раскладку: {}",
        "mirror_keyboard_no_device": "Устройство не выбрано",
        "mirror_btn_show": "Показать",
        "mirror_btn_stop": "Остановить",
        "mirror_starting": "Запуск трансляции…",
        "mirror_retrying_software": (
            "Аппаратный кодировщик не запустился, "
            "повторяю с программным кодировщиком…"
        ),
        "mirror_running_separate": "Трансляция запущена в отдельном окне",
        "mirror_running_software": (
            "Трансляция запущена в отдельном окне (программный кодировщик)"
        ),
        "mirror_finished": "Трансляция завершена (код {})",
        "mirror_failed": "Ошибка запуска: {}",
        "mirror_no_scrcpy": (
            "scrcpy не найден. Установите пакет scrcpy, "
            "чтобы открыть экран устройства."
        ),
        "mirror_stopped": "Трансляция остановлена",
        "mirror_no_device": "Устройство не выбрано",
        # Camera / webcam mode
        "hub_camera_title": "Веб-камера",
        "hub_camera_desc": (
            "Использовать камеру устройства как веб-камеру: "
            "предпросмотр, звук, запись и вывод в v4l2loopback."
        ),
        "camera_btn_start": "Запустить камеру",
        "camera_btn_stop": "Остановить",
        "camera_options_title": "Параметры камеры",
        "camera_settings_tooltip": "Настройки камеры",
        "camera_facing_label": "Камера",
        "camera_facing_back": "Задняя",
        "camera_facing_front": "Передняя",
        "camera_resolution_label": "Разрешение",
        "camera_resolution_native": "Как в устройстве",
        "camera_orientation_label": "Поворот",
        "camera_orientation_auto": "Авто",
        "camera_fps_label": "Кадров/с",
        "camera_audio_label": "Захват звука (при записи и прослушивании)",
        "camera_audio_source_mic": "Микрофон устройства",
        "camera_audio_source_output": "Звук устройства",
        "camera_listen_label": "Прослушивать на ПК",
        "camera_audio_hint": (
            "Захват звука устройства обычно доступен на Android 11+; "
            "при ошибке видео продолжит работать без звука."
        ),
        "camera_record_label": "Запись в файл",
        "camera_record_browse": "Обзор…",
        "camera_record_dialog_title": "Сохранить запись камеры",
        "camera_record_filter": "Видео (*.mp4);;Все файлы (*)",
        "camera_v4l2_label": "Виртуальная веб-камера (v4l2loopback)",
        "camera_v4l2_device": "Устройство",
        "camera_v4l2_hint": (
            "Модуль v4l2loopback не найден. Загрузите его командой: "
            "sudo modprobe v4l2loopback exclusive_caps=1 video_nr=2 "
            'card_label="Android Camera"'
        ),
        "camera_v4l2_unsupported": (
            "Эта сборка scrcpy не поддерживает вывод " "в v4l2loopback (--v4l2-sink)."
        ),
        "camera_v4l2_ready": "Виртуальная камера: {}",
        "camera_starting": "Запуск камеры…",
        "camera_running": "Камера запущена. Предпросмотр открыт в отдельном окне.",
        "camera_running_webcam": "Камера запущена. Предпросмотр открыт, виртуальная камера: {}",
        "camera_finished": "Камера остановлена (код {})",
        "camera_stopped": "Камера остановлена",
        "camera_failed": "Не удалось запустить камеру: {}",
        "camera_android_too_old": (
            "Камера недоступна: устройство работает на Android {}. "
            "Захват камеры через scrcpy поддерживается только в Android 12+."
        ),
        "camera_no_scrcpy": "scrcpy не найден. Установите пакет scrcpy.",
        "camera_no_device": "Устройство не выбрано",
    },
    LANG_EN: {
        "app_title": "Android App Manager",
        "app_subtitle": "Manage an Android device over ADB",
        "window_title": "Android App Manager",
        # Theme / language
        "theme_dark": "Dark theme",
        "theme_light": "Light theme",
        "lang_auto": "Language: auto",
        "lang_en": "English",
        "lang_ru": "Русский",
        # Generic
        "stat_en": "Enabled",
        "stat_dis": "Disabled",
        "type_all": "All types",
        "type_user": "User",
        "type_sys": "System",
        "status_all": "All statuses",
        "ready": "Ready",
        "btn_ok": "OK",
        "btn_cancel": "Cancel",
        "btn_close": "Close",
        "btn_refresh": "Refresh",
        "window_minimize": "Minimize",
        "window_maximize": "Maximize",
        "window_restore": "Restore",
        "window_close": "Close",
        "err_no_dev": "Select a device first",
        "err_no_selection": "Select at least one package",
        "err_adb_missing": "ADB not found. Install android-tools (adb).",
        "err_cmd": "Command failed:\n{}",
        "batch_running": "Processing {} of {}: {}",
        "batch_done": "Done: {} succeeded, {} failed",
        "batch_done_failures": "Failed to process {n} packages:\n\n{items}",
        # Home: devices screen
        "home_title": "Devices",
        "home_subtitle": "Pick a device to open its screen, manage apps or browse files",
        "home_usb_hint_title": "Connecting a device",
        "home_usb_hint": (
            "Enable Developer options: open Settings → About phone and tap "
            "“Build number” 7 times. Then open Developer options, "
            "turn on USB debugging and confirm the prompt on the phone screen."
        ),
        "btn_refresh_devices": "Refresh",
        "wifi_label": "Wi-Fi",
        "wifi_connect_ph": "IP address:port, e.g. 192.168.1.50:5555",
        "btn_connect": "Connect",
        "btn_discover_devices": "Find in network",
        "discover_tip": (
            "Searches for devices with Wi-Fi debugging enabled (mDNS) and "
            "ADB-over-TCP/IP devices on port 5555 in the local network"
        ),
        "discover_scanning": "Searching for devices on the network…",
        "discover_title": "Discovered devices",
        "discover_found": "Devices found: {}",
        "discover_none": (
            "No devices found on the network. Check the Wi-Fi connection "
            "or enter the IP address manually."
        ),
        "discover_failed": "Device search failed: {}",
        "no_devices_title": "No devices connected",
        "no_devices_hint": (
            "Connect a device over USB with USB debugging enabled, "
            "or connect over Wi-Fi. Confirm the authorization prompt "
            "on the phone screen."
        ),
        "device_card_unknown": "Android device",
        "badge_usb": "USB",
        "badge_wifi": "Wi-Fi",
        "devices_loaded": "Devices found: {}",
        "devices_scanning": "Scanning devices…",
        "wifi_connect_ok": "Connected: {}",
        "wifi_connect_fail": "Connection failed: {}",
        "wifi_connecting": "Connecting to {}…",
        "device_open_hint": "Open",
        # Device hub screen
        "btn_back_devices": "← All devices",
        "btn_back_device": "← Back to device",
        "hub_subtitle": "Choose what to do",
        "hub_apps_title": "Applications",
        "hub_apps_desc": (
            "Package list with search and filters, enable/disable, "
            "uninstall, install and export APK, batch operations."
        ),
        "hub_files_title": "Files",
        "hub_files_desc": (
            "Browse device storage, download and upload files, "
            "create folders, rename and delete items."
        ),
        "hub_mirror_title": "Device screen",
        "hub_mirror_desc": "Mirror the device screen with scrcpy in a separate window.",
        "hub_info_loading": "Reading device details…",
        # Apps page
        "apps_page_title": "Applications",
        "apps_tab_installed": "Installed",
        "apps_tab_recommended": "Recommended",
        "recommended_title": "Recommended",
        "recommended_subtitle": (
            "Useful apps: click a button to download and install it "
            "on the connected device."
        ),
        "recommended_category_phone": "Phone",
        "recommended_category_tv": "TV",
        "recommended_confirm_title": "Install application",
        "recommended_confirm_text": "Download and install “{0}” on device {1}?",
        "recommended_stage_resolve": "Resolving download for {0}…",
        "recommended_stage_download": "Downloading {0}…",
        "recommended_stage_download_progress": "Downloading {0}… {1}%",
        "recommended_stage_install": "Installing {0}…",
        "recommended_installed": "Installed: {0}",
        "recommended_installed_msg": "“{0}” has been installed.",
        "recommended_failed": "Failed to install “{0}”: {1}",
        "recommended_done_title": "Done",
        "recommended_error_title": "Installation error",
        "recommended_no_device": "No device selected",
        "search_ph": "Search by app name or package…",
        "loading_pkgs": "Loading apps…",
        "loaded_count": "Loaded apps: {}",
        "no_info": "No UAD data for this package",
        "info_hint": "Select an app in the list to see details",
        "col_app": "Application",
        "col_package": "Package",
        "col_status": "Status",
        "col_type": "Type",
        "select_all_visible": "Select all",
        "clear_selection": "Clear",
        "selected_count": "Selected: {}",
        "btn_refresh_apps": "Refresh list",
        "btn_update_uad": "Update UAD database",
        "btn_update_uad_tip": "Download the latest UAD list from its upstream source",
        "uad_updating": "Updating UAD database…",
        "uad_updated": "UAD database updated: {} entries",
        "uad_update_failed": "Could not update the UAD database:\n{}",
        "btn_install_apk": "Install APK",
        "btn_export_apk": "Export APK",
        "btn_export_list": "Export list",
        "export_list_dialog_title": "Save app list",
        "export_list_filter": "Markdown (*.md);;JSON (*.json);;CSV (*.csv);;Text (*.txt)",
        "export_list_ok": "App list saved: {}",
        "export_list_err": "Could not save the list: {}",
        "export_list_empty": "No loaded apps to export",
        "btn_enable": "Enable",
        "btn_disable": "Disable",
        "btn_uninstall": "Uninstall",
        "btn_enable_n": "Enable ({})",
        "btn_disable_n": "Disable ({})",
        "btn_uninstall_n": "Uninstall ({})",
        "batch_btn": "Package list…",
        "batch_btn_tip": "Mark packages pasted as text for disabling or uninstalling",
        "batch_title": "Packages from text",
        "batch_hint": (
            "Paste package names one per line or separated by commas/spaces. "
            "Found packages will be marked in the list."
        ),
        "batch_placeholder": "com.example.app\ncom.vendor.service",
        "batch_summary": "Found on device: {} · not found: {}",
        "batch_unknown": "Not found: {}",
        "batch_none": "No packages from the list were found",
        "batch_mark": "Mark in list",
        "batch_disable": "Disable",
        "batch_uninstall": "Uninstall",
        "batch_marked": "Marked in list: {}",
        "labels_progress": "Loading app names: {} of {}",
        "copy_pkg": "Copy package name",
        "toggle_check": "Toggle check",
        "info_title": "Package details",
        "info_status": "Status",
        "info_type": "Type",
        "info_path": "Path",
        "info_uad_list": "UAD list",
        "info_uad_removal": "Recommendation",
        "info_uad_description": "Description",
        "install_dialog_title": "Select APK file",
        "install_dialog_filter": "APK files (*.apk)",
        "install_ok": "APK installed",
        "install_err": "APK install error:\n{}",
        "export_dialog_title": "Save APK",
        "export_ok": "APK exported to {}",
        "export_err": "APK export error: {}",
        "export_select_one": "Select exactly one package to export",
        "confirm_uninstall_title": "Uninstall apps",
        "confirm_uninstall_body": "Uninstall selected packages ({})?\n\n{}",
        "confirm_uninstall_more": "…and {} more",
        "confirm_sys": "The selection includes system apps. This may break the device. Continue?",
        # Files page
        "files_page_title": "Files",
        "files_roots_label": "Go to",
        "col_name": "Name",
        "col_kind": "Type",
        "col_size": "Size",
        "col_modified": "Modified",
        "kind_dir": "Folder",
        "kind_file": "File",
        "btn_preview": "Preview",
        "btn_up": "Up",
        "btn_pull": "Download to PC",
        "btn_push": "Upload to device",
        "btn_mkdir": "New folder",
        "btn_rename": "Rename",
        "btn_delete": "Delete",
        "files_loading": "Reading files…",
        "files_loaded": "Items: {}",
        "files_empty": "Folder is empty",
        "files_confirm_delete_title": "Delete from device?",
        "files_confirm_delete_body": "Delete selected items ({})?\n\n{}",
        "files_confirm_delete_folders_note": "Folders will be deleted with their contents.",
        "files_mkdir_title": "New folder",
        "files_mkdir_prompt": "New folder name:",
        "files_rename_title": "Rename",
        "files_rename_prompt": "New name:",
        "files_invalid_name": "Invalid name: “/” and “.”, “..” are not allowed.",
        "files_name_required": "Enter a name",
        "files_push_title": "Select files to upload",
        "files_push_filter": "All files (*)",
        "files_pull_dir_title": "Choose a folder to save into",
        "files_pull_save_title": "Save file to PC",
        "files_done": "Done: {} succeeded, {} failed",
        "files_no_selection": "Select a file or folder",
        "files_path_label": "Path",
        "files_pull_ok": "Downloaded: {}",
        "files_upload_ok": "Files uploaded: {}",
        "files_deleted": "Deleted: {}",
        "files_preview_one": "Select a single file to preview",
        "preview_loading": "Downloading file for preview…",
        "preview_title": "Preview: {}",
        "preview_unavailable": "Preview is not available for this file",
        "preview_open_external": "Open in external application",
        "preview_play": "Play",
        "preview_pause": "Pause",
        "preview_text_truncated": "Only the beginning of the file is shown.",
        "preview_image_error": "Could not open the image",
        "preview_media_error": "The built-in player could not open the file",
        "preview_no_player": (
            "The built-in player is not available — "
            "open the file in an external application."
        ),
        "preview_failed": "Could not fetch the file for preview",
        # Screen mirroring
        "mirror_options_title": "Mirroring options",
        "mirror_settings_tooltip": "Mirroring settings",
        "mirror_opt_screen_off": "Turn phone screen off",
        "mirror_opt_stay_awake": "Keep the device awake",
        "mirror_opt_audio": "Play device audio",
        "mirror_opt_touches": "Show touches",
        "mirror_opt_auto_quality": "Auto quality by connection",
        "mirror_auto_quality_hint": "Auto: {} → {}p, bitrate {}",
        "mirror_bitrate": "Video bitrate",
        "mirror_max_size": "Max size",
        "mirror_native_size": "Native",
        "mirror_keyboard_mode_label": "Keyboard",
        "mirror_keyboard_uhid": "Physical (UHID)",
        "mirror_keyboard_sdk": "Text (SDK)",
        "mirror_keyboard_hint": (
            "UHID sends physical key presses: the layout is chosen on the device. "
            "Add Russian and English layouts in the physical keyboard settings; "
            "the Switch layout button sends Ctrl+Space to the device."
        ),
        "mirror_btn_keyboard_settings": "Keyboard settings",
        "mirror_btn_switch_layout": "Switch layout",
        "mirror_keyboard_settings_opened": "Physical keyboard settings opened on the device",
        "mirror_keyboard_settings_failed": "Could not open keyboard settings: {}",
        "mirror_keyboard_switch_ok": "Keyboard layout switched on the device",
        "mirror_keyboard_switch_failed": "Could not switch the keyboard layout: {}",
        "mirror_keyboard_no_device": "No device selected",
        "mirror_btn_show": "Show",
        "mirror_btn_stop": "Stop",
        "mirror_starting": "Starting mirroring…",
        "mirror_retrying_software": (
            "Hardware encoder failed, retrying with the software encoder…"
        ),
        "mirror_running_separate": "Mirroring in a separate window",
        "mirror_running_software": (
            "Mirroring in a separate window (software encoder)"
        ),
        "mirror_finished": "Mirroring finished (code {})",
        "mirror_failed": "Failed to start: {}",
        "mirror_no_scrcpy": "scrcpy not found. Install the scrcpy package to mirror the screen.",
        "mirror_stopped": "Mirroring stopped",
        "mirror_no_device": "No device selected",
        # Camera / webcam mode
        "hub_camera_title": "Webcam",
        "hub_camera_desc": (
            "Use the device camera as a webcam: preview, audio, "
            "recording and v4l2loopback output."
        ),
        "camera_btn_start": "Start camera",
        "camera_btn_stop": "Stop",
        "camera_options_title": "Camera options",
        "camera_settings_tooltip": "Camera settings",
        "camera_facing_label": "Camera",
        "camera_facing_back": "Back",
        "camera_facing_front": "Front",
        "camera_resolution_label": "Resolution",
        "camera_resolution_native": "Device default",
        "camera_orientation_label": "Rotation",
        "camera_orientation_auto": "Auto",
        "camera_fps_label": "FPS",
        "camera_audio_label": "Capture audio (recording and monitoring)",
        "camera_audio_source_mic": "Device microphone",
        "camera_audio_source_output": "Device audio",
        "camera_listen_label": "Play on PC",
        "camera_audio_hint": (
            "Device audio capture usually requires Android 11+; "
            "if it fails, video continues without audio."
        ),
        "camera_record_label": "Record to file",
        "camera_record_browse": "Browse…",
        "camera_record_dialog_title": "Save camera recording",
        "camera_record_filter": "Video (*.mp4);;All files (*)",
        "camera_v4l2_label": "Virtual webcam (v4l2loopback)",
        "camera_v4l2_device": "Device",
        "camera_v4l2_hint": (
            "v4l2loopback module not found. Load it with: "
            "sudo modprobe v4l2loopback exclusive_caps=1 video_nr=2 "
            'card_label="Android Camera"'
        ),
        "camera_v4l2_unsupported": (
            "This scrcpy build does not support v4l2loopback output " "(--v4l2-sink)."
        ),
        "camera_v4l2_ready": "Virtual camera: {}",
        "camera_starting": "Starting camera…",
        "camera_running": "Camera is running. Preview is open in a separate window.",
        "camera_running_webcam": "Camera is running. Preview is open; virtual camera: {}",
        "camera_finished": "Camera stopped (code {})",
        "camera_stopped": "Camera stopped",
        "camera_failed": "Failed to start camera: {}",
        "camera_android_too_old": (
            "Camera unavailable: device runs Android {}. "
            "scrcpy camera capture requires Android 12+."
        ),
        "camera_no_scrcpy": "scrcpy not found. Install the scrcpy package.",
        "camera_no_device": "No device selected",
    },
}


def get_strings(lang: str) -> dict:
    """Return the string table for a language, falling back to English."""
    return STRINGS.get(lang, STRINGS[LANG_EN])
