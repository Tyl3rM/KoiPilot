import os
import re

def do_replacements(text):
    # Order matters in case of partial overlaps, though here they are exactly matching different case variants.
    replacements = {
        'FrogPilot': 'KoiPilot',
        'FROGPILOT': 'KOIPILOT',
        'frogPilot': 'koiPilot',
        'Frogpilot': 'Koipilot',
        'frogpilot': 'koipilot'
    }
    
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text

def is_binary(file_path):
    try:
        with open(file_path, 'rb') as f:
            chunk = f.read(1024)
            if b'\0' in chunk:
                return True
            return False
    except:
        return True

def process_file_content(file_path):
    if is_binary(file_path):
        return
        
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        new_content = do_replacements(content)
        
        if content != new_content:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
    except Exception as e:
        # Ignore errors for things like unicode decoding issues in non-utf8 files
        pass

def main():
    root_dir = '/Users/tylermott/Coding/KoiPilot'
    
    # 1. Content Replacement
    print("Replacing contents...")
    for dirpath, dirnames, filenames in os.walk(root_dir):
        # Exclude .git
        if '.git' in dirnames:
            dirnames.remove('.git')
            
        for filename in filenames:
            file_path = os.path.join(dirpath, filename)
            # Exclude our own script just in case
            if file_path.endswith('rename_script.py'):
                continue
            process_file_content(file_path)
            
    # 2. File and Directory Renames
    print("Renaming paths...")
    paths_to_rename = []
    for dirpath, dirnames, filenames in os.walk(root_dir):
        if '.git' in dirnames:
            dirnames.remove('.git')
            
        for name in filenames + dirnames:
            new_name = do_replacements(name)
            if name != new_name:
                paths_to_rename.append(os.path.join(dirpath, name))
                
    # Sort paths by depth descending so we rename deepest files/folders first
    paths_to_rename.sort(key=lambda x: x.count(os.sep), reverse=True)
    
    for old_path in paths_to_rename:
        dir_name = os.path.dirname(old_path)
        base_name = os.path.basename(old_path)
        new_base = do_replacements(base_name)
        new_path = os.path.join(dir_name, new_base)
        
        try:
            os.rename(old_path, new_path)
            print(f"Renamed: {old_path} -> {new_path}")
        except Exception as e:
            print(f"Failed to rename {old_path}: {e}")

if __name__ == '__main__':
    main()
