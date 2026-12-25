<p align="center">
  <img src="https://raw.githubusercontent.com/otetswoo/Adb-AppManager-GUI/main/src/android_manager/ui/icons/icon-256.png" width="128" height="128" alt="Android App Manager">
</p>

<h1 align="center">Android App Manager</h1>

<p align="center">
  <b>Управляйте приложениями Android прямо с компьютера.</b><br>
  Управление установленными приложениями через ADB в Linux: просмотр, поиск, включение, отключение, удаление и экспорт APK, а также трансляция экрана устройства через scrcpy.
</p>

<p align="center"><a href="README.md">English</a> · <b>Русский</b></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="Лицензия: MIT"></a>
  <a href="https://github.com/otetswoo/Adb-AppManager-GUI/actions/workflows/python-tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/otetswoo/Adb-AppManager-GUI/python-tests.yml?branch=main&style=flat-square&label=CI" alt="CI"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Linux-555?style=flat-square&logo=linux&logoColor=white" alt="Linux">
  <a href="docs/ru/building.md"><img src="https://img.shields.io/badge/DEB%20%7C%20RPM-555?style=flat-square" alt="Пакеты DEB и RPM"></a>
  <img src="https://img.shields.io/badge/PyQt5-555?style=flat-square" alt="PyQt5">
  <img src="https://img.shields.io/badge/scrcpy-optional-555?style=flat-square" alt="scrcpy по желанию">
</p>

## Сборка и запуск

Установка или обновление из последнего релиза GitHub одной командой — скрипт сам определит дистрибутив (DEB/RPM), установит пакет и обновит кеши иконок:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/Adb-AppManager-GUI/main/instal.sh | bash
```

С `--dry-run` скрипт скачает пакет и покажет, что будет установлено, не меняя систему; справка — `--help`:
`curl -fsSL .../instal.sh | bash -s -- --dry-run`.

Требования: Linux, Python 3.10+, PyQt5, `adb` (пакет `android-tools` в ALT Linux, `adb` в Debian/Ubuntu). Для трансляции экрана нужен `scrcpy`.

Запуск из исходников:

```sh
git clone https://github.com/otetswoo/Adb-AppManager-GUI.git
cd Adb-AppManager-GUI
python3 -m pip install --user -r requirements.txt
python3 main.py
```

Для сборки пакетов выполните `bash scripts/build_all.sh` (нужны `dpkg-deb` и `rpmbuild`); подробности — в [docs/ru/building.md](docs/ru/building.md). Установка, удаление и первый запуск описаны в [docs/ru/install.md](docs/ru/install.md).

На устройстве включите **Для разработчиков → Отладка по USB** и подтвердите запрос авторизации на экране телефона, когда он появится.

## Что умеет

**🪟 Интерфейс**
- Оформление в стиле Adwaita, созвучное актуальному GNOME: плоская верхняя панель, карточки со скруглением углов 12 px, элементы управления 8 px, синий акцент GNOME и согласованные светлая и тёмная палитры.
- Элементы в стиле Adwaita: выпадающие списки с шевроном, скруглённые флажки с галочкой и панели инструментов — плоский стиль, без рельефа.
- Навигация от устройства: главный экран показывает доступные устройства; выбор устройства открывает меню с тремя действиями — «Экран устройства», «Приложения», «Файлы».
- В общей верхней панели остаются переключатели темы и языка; на каждой странице есть кнопка возврата и собственные элементы управления.
- Сдержанная тёмная и светлая тема в стиле других десктопных проектов автора; выбор запоминается между запусками. Согласованная палитра и собственные флажки сохраняют читаемость элементов в обеих темах.
- Автоматическое определение языка (русский/английский) по системной локали; язык можно сменить в верхней панели (`Авто / English / Русский`).
- Контекстное меню пакета: копировать имя пакета, переключить отметку.

**📱 Устройства**
- Главный экран показывает карточки устройств, подключённых по USB или через `adb connect`: производитель, модель, версия Android, серийный номер и метка USB или Wi-Fi.
- Кнопка «Обновить» заново ищет устройства; панель Wi-Fi на том же экране подключает устройство через `adb connect` прямо из приложения.

**🧩 Список приложений**
- Столбцы: название приложения (читается из манифеста APK (AndroidManifest.xml) и ресурсов на устройстве и кешируется в `~/.cache/adb-app-manager/labels.json`), имя пакета, иконка статуса (зелёная галочка — включено, красный минус — отключено) и иконка типа (чип — системное, силуэт человека — пользовательское); у обеих иконок есть подсказки при наведении.
- Пока название не получено, показывается имя, выведенное из имени пакета; названия загружаются в фоне, ход виден в строке состояния.

**🔍 Поиск и фильтры**
- Поиск ищет и по названию приложения, и по имени пакета; фильтры по типу (пользовательские/системные) и статусу (включено/отключено) работают с новыми столбцами.

**✅ Пакетные операции**
- Флажки в строках таблицы отмечают сразу несколько пакетов; флажок в заголовке столбца и кнопки «Выбрать все» / «Снять выделение» затрагивают только строки, видимые после фильтрации.
- Массовые включение, отключение и удаление с предварительным подтверждением, индикатором выполнения и отчётом об ошибках по каждому пакету.
- Клавиша `Space` переключает отметку текущей строки.
- Кнопка «Список пакетов…» открывает окно, куда можно вставить имена пакетов текстом (по одному на строке, через запятую или пробел): найденные на устройстве пакеты отмечаются в общем списке, после чего их можно отключить или удалить одной кнопкой; ненайденные имена перечисляются отдельно.

**📦 APK-файлы**
- Установка APK на выбранное устройство (`adb install -r`).
- Экспорт базового APK выбранного пакета в локальный файл.

**📁 Файлы**
- Просмотр хранилища устройства через ADB: панель пути с кнопками «Вверх», быстрым переходом (`/sdcard`, `/storage/emulated/0`, `/sdcard/Download`, `/sdcard/DCIM`, `/sdcard/Pictures`, `/`), текущим путём и обновлением; двойной щелчок открывает папку.
- Таблица имён, типов, размеров и даты изменения с множественным выбором.
- «Просмотр» (или двойной щелчок по файлу): изображения, текст, аудио и видео открываются в окне предпросмотра; для аудио и видео используется встроенный проигрыватель, а файл всегда можно открыть во внешнем приложении.
- «Сохранить на ПК» (один файл в выбранный путь, папки или несколько элементов в каталог), «Скопировать на устройство» (один или несколько файлов), «Новая папка», «Переименовать», рекурсивное «Удалить» с подтверждением, ходом выполнения и отчётом об ошибках по каждому элементу.

**🖥️ Трансляция экрана**
- При открытии страницы трансляция сразу запускается внутри основного окна: окно scrcpy встраивается в нижнюю часть страницы (на GNOME Wayland приложение по умолчанию использует X11-плагин через XWayland, даже если глобально задан `QT_QPA_PLATFORM=wayland`; чтобы оставить нативный Wayland, задайте `ADB_APP_NATIVE_WAYLAND=1` — показ экрана в основном окне тогда недоступен, остаётся отдельное окно; для встраивания нужны `xdotool` или `wmctrl`).
- Блок параметров трансляции свёрнут по умолчанию и разворачивается кнопкой, оставляя место экрану: выключать экран телефона, не давать устройству засыпать, передавать звук, показывать касания, битрейт видео и максимальный размер.
- Кнопка «Отдельное окно» запускает scrcpy обычным отдельным окном, «Остановить трансляцию» завершает сеанс.
- Режим «Не засыпать»: перед сеансом запоминает тайм-аут экрана, `stay_on_while_plugged_in` и состояние Doze, а после его завершения восстанавливает их.
- Управление мышью и клавиатурой работает в окне scrcpy, как в отдельных скриптах автора.

**🗂️ Сведения Universal Android Debloater**
- Панель сведений показывает список UAD, рекомендацию по удалению и описание для известных пакетов.

**💻 Платформа**
- Linux (X11 или Wayland), Python 3.10+, PyQt5, `adb`; `scrcpy` необязателен и нужен только для трансляции.
- Тему и язык не нужно настраивать вручную: приложение само хранит их через QSettings в `~/.config/otetswoo/adb-app-manager.conf`.

## Скриншоты

<p align="center">
  <img src="docs/images/devices-ru.png" width="600" alt="Главный экран «Устройства»">
</p>

<p align="center">
  <img src="docs/images/device-menu-ru.png" width="440" alt="Меню устройства: экран, приложения, файлы">
  <img src="docs/images/files-ru.png" width="440" alt="Страница «Файлы»">
</p>

<p align="center">
  <img src="docs/images/main-window-ru.png" width="600" alt="Страница «Приложения», светлая тема (русский)">
</p>

<p align="center">
  <img src="docs/images/mirror-ru.png" width="600" alt="Страница «Трансляция экрана» со свёрнутыми параметрами">
</p>

<p align="center">
  <img src="docs/images/batch-dialog-ru.png" width="520" alt="Окно ввода списка пакетов">
</p>

<p align="center">
  <img src="docs/images/preview-ru.png" width="520" alt="Окно предпросмотра файла">
</p>

## Документация

- [Установка, обновление, удаление](docs/ru/install.md) · [English](docs/install.md)
- [Использование и интерфейс](docs/ru/usage.md) · [English](docs/usage.md)
- [Требования, сборка, тесты](docs/ru/building.md) · [English](docs/building.md)
- [Поиск и устранение проблем](docs/ru/troubleshooting.md) · [English](docs/troubleshooting.md)
- [Английский README](README.md)
- [CHANGELOG.md](CHANGELOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [AUTHORS.md](AUTHORS.md) · [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)

## Участие и благодарности

Ошибки и идеи: [issues](https://github.com/otetswoo/Adb-AppManager-GUI/issues). Правила и проверки: [CONTRIBUTING.md](CONTRIBUTING.md).

Android App Manager — форк проекта [Adb-AppManager-GUI](https://github.com/mehran-mousavi/Adb-AppManager-GUI) Мехрана Мусави (Mehran Mousavi). Данные о пакетах взяты из проекта Universal Android Debloater; подробности — в [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Автор и сопровождающий: Владимир Калюжин ([otetswoo](https://github.com/otetswoo)).

## Лицензия

[MIT](LICENSE).
