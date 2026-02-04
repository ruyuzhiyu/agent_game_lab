"""
版本备份和恢复工具
用于在没有Git的情况下管理版本
"""
import shutil
import json
from pathlib import Path
from datetime import datetime


def backup_version(version_name: str):
    """备份当前版本的核心文件"""

    # 创建备份目录
    backup_dir = Path(f"backups/{version_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    backup_dir.mkdir(parents=True, exist_ok=True)

    # 需要备份的核心文件
    core_files = [
        "config.py",
        "llm.py",
        "tools.py",
        "agent.py",
        "prompts.py",
        "answer_processing.py",
        "evaluate.py",
    ]

    # 备份核心文件
    backed_up = []
    for file in core_files:
        src = Path(file)
        if src.exists():
            dst = backup_dir / file
            shutil.copy2(src, dst)
            print(f"[OK] Backed up: {file}")
            backed_up.append(file)
        else:
            print(f"[SKIP] File not found: {file}")

    # 备份文档
    docs = [
        "VERSION_V1.0.md",
        "FINAL_STATISTICS.md",
        "SUCCESS_LIST.md",
        "predictions_v1.0.jsonl"
    ]

    for doc in docs:
        src = Path(doc)
        if src.exists():
            dst = backup_dir / doc
            shutil.copy2(src, dst)
            print(f"[OK] Backed up: {doc}")
            backed_up.append(doc)
        else:
            print(f"[SKIP] File not found: {doc}")

    # 创建版本信息文件
    version_info = {
        "version": version_name,
        "backup_time": datetime.now().isoformat(),
        "files": backed_up
    }

    with open(backup_dir / "version_info.json", "w", encoding="utf-8") as f:
        json.dump(version_info, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Version {version_name} backed up to: {backup_dir}")
    print(f"Total files backed up: {len(backed_up)}")
    return backup_dir


def restore_version(backup_dir: str):
    """从备份恢复版本"""
    backup_path = Path(backup_dir)

    if not backup_path.exists():
        print(f"❌ Backup directory not found: {backup_dir}")
        return False

    # 读取版本信息
    version_info_file = backup_path / "version_info.json"
    if not version_info_file.exists():
        print(f"❌ Version info not found in backup")
        return False

    with open(version_info_file, "r", encoding="utf-8") as f:
        version_info = json.load(f)

    print(f"Restoring version: {version_info['version']}")
    print(f"Backup time: {version_info['backup_time']}")
    print()

    # 恢复所有文件
    restored = 0
    for file in version_info['files']:
        src = backup_path / file
        dst = Path(file)
        if src.exists():
            # 创建目标目录（如果不存在）
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            print(f"[OK] Restored: {file}")
            restored += 1
        else:
            print(f"[SKIP] File not found in backup: {file}")

    print(f"\n✅ Version {version_info['version']} restored successfully")
    print(f"Total files restored: {restored}")
    return True


def list_backups():
    """列出所有可用的备份"""
    backups_dir = Path("backups")

    if not backups_dir.exists():
        print("No backups found. Create one with: python backup_version.py backup v1.0")
        return

    backups = sorted(backups_dir.glob("*/version_info.json"), key=lambda p: p.stat().st_mtime, reverse=True)

    if not backups:
        print("No backups found.")
        return

    print("Available backups:")
    print("=" * 80)

    for backup_info in backups:
        with open(backup_info, "r", encoding="utf-8") as f:
            info = json.load(f)

        backup_dir = backup_info.parent
        print(f"Version: {info['version']}")
        print(f"Time:    {info['backup_time']}")
        print(f"Path:    {backup_dir}")
        print(f"Files:   {len(info['files'])}")
        print("-" * 80)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Version Backup and Restore Tool")
        print("=" * 80)
        print()
        print("Usage:")
        print("  python backup_version.py backup <version_name>")
        print("  python backup_version.py restore <backup_dir>")
        print("  python backup_version.py list")
        print()
        print("Examples:")
        print("  python backup_version.py backup v1.0")
        print("  python backup_version.py restore backups/v1.0_20260118_073000")
        print("  python backup_version.py list")
        sys.exit(1)

    command = sys.argv[1]

    if command == "backup":
        version_name = sys.argv[2] if len(sys.argv) > 2 else "v1.0"
        backup_version(version_name)
    elif command == "restore":
        backup_dir = sys.argv[2] if len(sys.argv) > 2 else None
        if not backup_dir:
            print("Please specify backup directory")
            print("Use 'python backup_version.py list' to see available backups")
            sys.exit(1)
        restore_version(backup_dir)
    elif command == "list":
        list_backups()
    else:
        print(f"Unknown command: {command}")
        print("Valid commands: backup, restore, list")
        sys.exit(1)
