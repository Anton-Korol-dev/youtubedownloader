# build_exe.py
# Скрипт для создания исполняемого файла

import PyInstaller.__main__
import os
import sys

def build_exe():
    """Создает исполняемый файл"""
    
    # Параметры для PyInstaller
    args = [
        'youtube_downloader.py',      # Основной файл
        '--onefile',                  # Один файл
        '--windowed',                 # Без консоли (для GUI)
        '--name=YouTubeDownloader',   # Имя файла
        '--icon=icon.ico',           # Иконка (если есть)
        '--add-data=icon.ico;.',     # Добавить иконку в ресурсы
        '--hidden-import=tkinter',    # Скрытые импорты
        '--hidden-import=threading',
        '--hidden-import=subprocess',
        '--clean',                    # Очистить временные файлы
        '--noconfirm',               # Не спрашивать подтверждение
    ]
    
    print("Начинаю сборку исполняемого файла...")
    print("Это может занять несколько минут...")
    
    try:
        PyInstaller.__main__.run(args)
        print("\n✓ Сборка завершена успешно!")
        print("Исполняемый файл находится в папке 'dist'")
        
        # Проверяем размер файла
        exe_path = os.path.join('dist', 'YouTubeDownloader.exe')
        if os.path.exists(exe_path):
            size_mb = os.path.getsize(exe_path) / (1024 * 1024)
            print(f"Размер файла: {size_mb:.1f} МБ")
        
    except Exception as e:
        print(f"✗ Ошибка при сборке: {e}")
        return False
    
    return True

# Проверяем наличие PyInstaller
try:
    import PyInstaller
except ImportError:
    print("PyInstaller не найден. Устанавливаю...")
    os.system("pip install pyinstaller")
    import PyInstaller

build_exe()