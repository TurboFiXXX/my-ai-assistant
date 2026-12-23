MY AI ASSISTANT — ПОДГОТОВКА WINDOWS-СБОРКИ 4.9.0

ЧТО ПОДГОТОВЛЕНО
- Исходник на базе 4.8 с разделением каталога программы и пользовательских данных.
- Однократный перенос старой базы и JSON-настроек в %APPDATA%\MyAIAssistant.
- Существующие файлы назначения не перезаписываются.
- Рабочая папка для создаваемых по умолчанию файлов: %APPDATA%\MyAIAssistant\Files.
- Скрипт сборки PyInstaller (onedir): build_windows.bat.
- Сценарий установщика Inno Setup 6: installer\MyAIAssistant.iss.
- Иконка приложения: assets\alex.ico.

ТРЕБОВАНИЯ
- Windows 10/11 x64.
- Python 3.12 x64 (для сборки; на компьютере пользователя после установки Python не нужен).
- Inno Setup 6 (для создания установщика).
- Ollama установлен и запущен отдельно на localhost:11434.
- Модель qwen3:8b должна быть загружена в Ollama. Модель не включена в установщик.

СБОРКА
1. Распакуй всю папку alex_windows_release, например в F:\MyAI_Build.
2. Установи Python 3.12 x64 и Inno Setup 6.
3. Дважды щёлкни build_windows.bat и дождись сообщения Build complete.
4. Проверь запуск dist\MyAIAssistant\MyAIAssistant.exe.
5. Открой installer\MyAIAssistant.iss в Inno Setup Compiler и нажми Compile.
6. Готовый установщик появится в папке release.

ДАННЫЕ И ОБНОВЛЕНИЯ
Пользовательские данные хранятся отдельно от приложения:
%APPDATA%\MyAIAssistant\assistant_memory.db
%APPDATA%\MyAIAssistant\voice_settings.json
%APPDATA%\MyAIAssistant\personality_settings.json
%APPDATA%\MyAIAssistant\theme_settings.json
%APPDATA%\MyAIAssistant\Files\

Перед установкой/обновлением сценарий Inno Setup копирует базу и JSON-настройки в
%APPDATA%\MyAIAssistant\Backups. Удаление приложения не удаляет пользовательские данные.
Не удаляй эту папку вручную, если хочешь сохранить память и настройки.

ГОЛОС
Озвучивание использует встроенную Windows System.Speech и установленные голоса Windows.
Голосовой ввод требует Vosk-модель vosk-model-small-ru-0.22. Если она у тебя уже есть,
помести папку модели в %APPDATA%\MyAIAssistant\vosk-model-small-ru-0.22.

ВАЖНО О ПРОВЕРКЕ
Исходник проверен компилятором Python на синтаксические ошибки. Полноценный GUI-тест,
PyInstaller-сборка и тест установщика должны выполняться на Windows. После сборки проверь:
1) запуск приложения и подключение к Ollama;
2) создание нового чата, закрытие/повторный запуск и сохранение истории;
3) наличие прежних записей долговременной памяти;
4) сохранение/повторное открытие настроек характера и голоса;
5) озвучивание ответа и голосовой ввод (при наличии Vosk-модели);
6) создание файла в Инструментах компьютера и редактирование с .bak;
7) установку поверх предыдущей версии и сохранность данных.
