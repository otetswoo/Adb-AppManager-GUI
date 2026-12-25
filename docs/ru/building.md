# Требования, сборка, тесты

## Поддерживаемая платформа

- рабочий стол Linux (X11 или Wayland);
- Python 3.10+;
- зависимости времени выполнения: PyQt5 ≥ 5.15, `adb`; `scrcpy` необязателен (только трансляция экрана);
- других Python-пакетов для работы не требуется.

## Среда разработки

```sh
git clone https://github.com/otetswoo/Adb-AppManager-GUI.git
cd Adb-AppManager-GUI
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

В `requirements-dev.txt` входят PyQt5, pytest, pytest-qt, flake8, black и mypy.

## Запуск приложения

```sh
python3 main.py
```

Точка входа добавляет `src/` в `sys.path` и вызывает `android_manager.main.main()`. В установленном окружении модуль также можно запустить как `python3 -m android_manager.main`.

## Тесты и проверки

```sh
QT_QPA_PLATFORM=offscreen python3 -m pytest tests/ -v
flake8 src/ --max-line-length=100
black --check src/
```

UI-тесты идут без экрана через платформенный плагин Qt `offscreen` и используют демонстрационные данные, поэтому ни устройство, ни `adb` не нужны. Тесты покрывают:

- проверку имён пакетов, путей APK, идентификаторов устройств и Wi-Fi-адресов;
- определение локали (русский/английский) и явное переопределение языка;
- разбор вывода ADB (`devices`, `pm list packages`, `getprop`, распознавание ошибок);
- построение команды scrcpy и работу пакетного обработчика;
- вспомогательные функции файлового менеджера: разбор `ls -la`, работа с путями, проверка имён, безопасное экранирование shell-аргументов;
- вспомогательные функции предпросмотра (`detect_preview_kind`, обрезка текста), окно предпросмотра и сценарий предпросмотра в «Файлах»;
- извлечение названий APK (манифест AXML, разрешение `resources.arsc`, запасное имя из пакета, ключи кеша);
- столбцы и иконки таблицы приложений, поиск по названию, скрытые отмеченные пакеты и диалог ввода списка пакетов;
- отрисовка Adwaita-списков, логика выбора X11 и поиск окна scrcpy;
- UI-smoke-тесты в offscreen-режиме: карточки устройств, навигация через меню, множественный выбор, фильтры, смена языка, панель сведений, переходы по файлам, сворачивание параметров и автозапуск трансляции.

## Сборка пакетов

Скрипты в `scripts/` собирают пакеты из рабочего дерева.

### DEB

Нужен `dpkg-deb`. Запуск:

```sh
bash scripts/build_deb.sh
```

Результат: `adb-appmanager-gui_0.2.0_all.deb`. Приложение ставится в `/opt/adb-appmanager-gui`, добавляются `/usr/bin/adb-appmanager`, запись в меню и значок 256×256.

### RPM

Нужен `rpmbuild`. Запуск:

```sh
bash scripts/build_rpm.sh
```

Результат: `adb-appmanager-gui-0.2.0-1.noarch.rpm`.

### Оба пакета

```sh
bash scripts/build_all.sh
```

Скрипт проверяет наличие `python3`, `dpkg-deb` и `rpmbuild`, затем запускает обе сборки.

## CI

`.github/workflows/python-tests.yml` запускается на push и pull request для Python 3.10–3.13: ставит зависимости, запускает pytest с `QT_QPA_PLATFORM=offscreen`, flake8 и `black --check`.

## Файлы данных

`uad_lists.json` лежит в корне репозитория. `UADLoader` ищет его рядом с модулем, в корне пакета (установленная раскладка), в корне репозитория, в `data/` относительно рабочего каталога и в `~/.local/share/android-manager/`.
