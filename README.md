<div align="center">

# 🖥️✨ PC Remote AI

**Управляйте Windows-компьютером с Android-смартфона: тачпад, медиа-пульт, Wake-on-LAN и встроенный ИИ-ассистент (Antigravity) в современном интерфейсе с переливающимся Aurora-фоном.**

[![Android](https://img.shields.io/badge/Android-8.0%2B%20(API%2026)-3DDC84?style=for-the-badge&logo=android&logoColor=white)](android-app/)
[![Kotlin](https://img.shields.io/badge/Kotlin-Jetpack%20Compose-7F52FF?style=for-the-badge&logo=kotlin&logoColor=white)](android-app/)
[![Python](https://img.shields.io/badge/Python-3.11%2B%20FastAPI-3776AB?style=for-the-badge&logo=python&logoColor=white)](pc-server/)
[![Windows](https://img.shields.io/badge/Windows-Win32%20Native-0078D6?style=for-the-badge&logo=windows&logoColor=white)](pc-server/win_control.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

> 📖 **[Читать полный пошаговый туториал (TUTORIAL.md)](TUTORIAL.md)** • 📦 **[Скачать готовый APK (Releases)](../../releases)**

</div>

---

## ✨ Возможности

| Модуль | Что умеет |
| :--- | :--- |
| 🎨 **Aurora UI** | Плавный переливающийся градиентный фон (Canvas + `InfiniteTransition`) и полупрозрачные «стеклянные» карточки (`GlassCard`) |
| 🖱️ **Тачпад и клавиатура** | Управление курсором пальцем, тап (ЛКМ), двойной тап, долгое нажатие (ПКМ), полоса скролла, ввод текста (RU/EN Unicode) + `Enter` / `Backspace` |
| 🎛️ **Медиа-пульт и макросы** | Громкость, Mute, Play/Pause, переключение треков, горячие клавиши Windows (`Alt+Tab`, `Win+D`, `F11`, `Ctrl+C/V/Z/W`, `PrtScr`, стрелки) |
| ⚡ **Wake-on-LAN и питание** | Пробуждение ПК из сна по UDP Magic Packet (порт 9), блокировка экрана, сон, перезагрузка и выключение (с диалогом подтверждения) |
| 🤖 **ИИ-чат (Antigravity)** | Прямое подключение к локальному Antigravity `ConversationService`, уведомления **«Работа завершена»**, интерактивные вопросы с кнопками-вариантами и системные пуши Android |
| 🔒 **Лёгкость и безопасность** | Авторизация по PIN-коду, ~45–70 МБ RAM, ~0% CPU в простое, без тяжёлых нативных зависимостей |

---

## 🏗️ Архитектура

```mermaid
flowchart LR
    Phone["📱 Android App<br/>(Jetpack Compose + OkHttp)"]
    Router["🌐 Wi-Fi / Tailscale / USB<br/>(WebSocket :8765)"]
    WoL["⚡ UDP Magic Packet<br/>(Port 9 / Broadcast)"]
    Server["💻 Windows Server<br/>(FastAPI + Uvicorn)"]
    Win32["🪟 Win32 ctypes<br/>(Mouse, Keyboard, Power)"]
    AI["🤖 Antigravity Bridge<br/>(ConversationService / Gemini API)"]

    Phone <-->|"WS / REST (PIN)"| Router
    Router <--> Server
    Phone -.->|"Wake-on-LAN"| WoL
    WoL -.->|"Wake PC"| Server
    Server --> Win32
    Server <--> AI
```

---

## 📂 Структура репозитория

```text
pc-remote-ai/
├── android-app/                     # Android-клиент (Kotlin + Jetpack Compose + Material 3)
│   └── app/src/main/kotlin/com/pcremote/ai/
│       ├── MainActivity.kt          # Точка входа, тема, разрешения уведомлений
│       ├── network/
│       │   ├── PcRemoteClient.kt    # OkHttp WebSocket-клиент и парсер событий
│       │   └── WakeOnLan.kt         # Отправка UDP Magic Packet
│       └── ui/
│           ├── RemoteViewModel.kt   # Состояние, SharedPreferences, Android Notifications
│           ├── components/
│           │   └── AuroraBackground.kt  # Переливающийся фон + GlassCard
│           └── screens/
│               └── RemoteApp.kt     # 4 вкладки (Тачпад, Пульт, Питание, ИИ) + настройки
├── pc-server/                       # Сервер для Windows (Python + FastAPI)
│   ├── server.py                    # WebSocket /ws + REST /api/*
│   ├── win_control.py               # Нативный Win32 SendInput / Lock / Sleep / Shutdown
│   ├── antigravity_bridge.py        # Интеграция с Antigravity + Gemini API fallback
│   ├── requirements.txt             # Python-зависимости
│   └── start_server.ps1             # Скрипт быстрого запуска на Windows
├── .gitignore
├── LICENSE
└── README.md
```

---

## 🚀 Быстрый старт

### 1. Запуск сервера на Windows

Требуется **Python 3.11+**.

```powershell
cd pc-server
.\start_server.ps1 -Pin 1234 -Port 8765
```

Скрипт сам создаст `.venv`, установит зависимости и выведет в консоль `IP`, `MAC` и `PIN`.

> **Для работы по Wi-Fi** откройте порт `8765` в Брандмауэре Windows (в PowerShell от имени администратора):
> ```powershell
> New-NetFirewallRule -DisplayName "PC Remote AI (TCP 8765)" -Direction Inbound -Protocol TCP -LocalPort 8765 -Action Allow -Profile Any
> ```

### 2. Сборка Android-приложения

Требуется **JDK 17+** и **Android SDK (API 36)**.

```powershell
cd android-app
.\gradlew.bat assembleDebug
```

Готовый APK появится в `android-app/app/build/outputs/apk/debug/app-debug.apk`.
Установить на подключённый по USB смартфон:

```powershell
adb install -r app\build\outputs\apk\debug\app-debug.apk
```

### 3. Подключение

1. Откройте **PC Remote AI** на телефоне и нажмите **⚙️** (справа вверху).
2. Введите локальный **IP** компьютера, порт (`8765`), **PIN** (`1234`) и **MAC-адрес** вашей Ethernet-карты (для Wake-on-LAN).
3. Нажмите **«Подключиться»** — индикатор в шапке станет зелёным.

---

## 🌍 Пробуждение и управление вне дома

- **Пробуждение из сна (Wake-on-LAN):** включите *Wake on Magic Packet* в BIOS и в Диспетчере устройств Windows (в свойствах сетевой карты Ethernet). Вне дома удобнее всего отправлять Magic Packet через облачное приложение вашего роутера (например, **Keenetic**).
- **Удалённое управление по 4G/5G:** установите **Tailscale** (или **WireGuard** на роутере) на ПК и телефон — в приложении укажите Tailscale IP компьютера (`100.x.y.z`), и все функции, включая ИИ-чат, будут безопасно работать из любой точки мира.

---

## 🔌 API сервера

| Метод / Путь | Описание |
| :--- | :--- |
| `GET /api/info?pin=...` | Имя ПК, локальный IP, MAC-адрес и статус ИИ-моста |
| `WS /ws?pin=...` | Двусторонний канал: `move`, `click`, `scroll`, `key`, `text`, `power`, `ai_prompt` |
| `POST /api/ai/prompt` | Отправить текстовый запрос в Antigravity |
| `POST /api/ai/notify` | Отправить уведомление или вопрос с вариантами ответа прямо в Android-приложение |
| `GET /api/ai/messages` | Получить историю сообщений ИИ-чата |

Пример отправки уведомления о завершении работы в приложение:

```bash
curl -X POST "http://127.0.0.1:8765/api/ai/notify?pin=1234" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Antigravity — работа завершена",
    "text": "Сборка проекта успешно завершена!",
    "status": "completed",
    "needs_reply": false
  }'
```

---

## 📄 Лицензия

Проект распространяется под лицензией [MIT](LICENSE).


---

## 💬 Поддержка и обратная связь

Если возникнут проблемы, вопросы или предложения по проекту — пишите в Telegram: **[@UHCplayer](https://t.me/UHCplayer)**
