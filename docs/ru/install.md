# Установка, обновление, удаление

## Требования

- рабочий стол Linux (сеанс X11 или Wayland);
- Python 3.10+ с PyQt5;
- `adb` (Android platform tools): пакет `android-tools` в ALT Linux, `adb` в Debian/Ubuntu;
- по желанию: `scrcpy` для трансляции экрана.

На устройстве Android включите **Настройки → О телефоне → 7 раз нажмите на «Номер сборки»**, затем **Для разработчиков → Отладка по USB**. Подключите устройство кабелем и подтвердите запрос авторизации на экране телефона.

## Запуск из исходников

```sh
git clone https://github.com/otetswoo/Adb-AppManager-GUI.git
cd Adb-AppManager-GUI
python3 -m pip install --user -r requirements.txt
python3 main.py
```

Аккуратнее — использовать виртуальное окружение:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Пакеты DEB и RPM

В репозитории есть скрипты сборки (собирают пакеты из текущего рабочего дерева):

```sh
bash scripts/build_all.sh
```

Результат — `adb-appmanager-gui_0.5.0_all.deb` и `adb-appmanager-gui-0.5.0-1.noarch.rpm`. Зависимости для сборки и отдельные скрипты описаны в [building.md](building.md).

Установка в Debian/Ubuntu:

```sh
sudo apt install ./adb-appmanager-gui_0.5.0_all.deb
```

Установка в ALT Linux:

```sh
sudo apt-get install -y -- "$(realpath adb-appmanager-gui-0.5.0-1.noarch.rpm)"
```

Скрипты устанавливают приложение в `/opt/adb-appmanager-gui`, добавляют запускаемый файл `adb-appmanager`, запись в меню и значок 256×256. Пакет просит `pip3` доустановить PyQt5 после установки, если его нет; в дистрибутивах с системным пакетом PyQt5 лучше поставить его заранее, чтобы установка не обращалась к сети.

## Обновление

- Для клона исходников: `git pull` и перезапуск приложения.
- Для пакетов: пересоберите и установите новый пакет так же, как выше; старые файлы в `/opt/adb-appmanager-gui` заменяются менеджером пакетов.

Настройки (язык и тема) хранятся в `~/.config/otetswoo/adb-app-manager.conf` и сохраняются при обновлении и удалении.

## Удаление

```sh
# Debian / Ubuntu
sudo apt remove adb-appmanager-gui

# ALT Linux
sudo apt-get remove adb-appmanager-gui
```

Скрипты пакета ставят PyQt5 через `pip3`, только если его не было. Если он был установлен так, удалите вручную (`pip3 uninstall PyQt5`) или оставьте для других Qt-приложений.
