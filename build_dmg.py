#!/usr/bin/env python3
"""
Build script for creating DMG installer for Rama Hugging Face Downloader.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def create_dmg(app_path: Path, output_path: Path, volume_name: str):
    """Create a DMG disk image from the app bundle."""
    
    # Create temporary directory for DMG contents
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        dmg_contents = temp_path / volume_name
        dmg_contents.mkdir()
        
        # Copy app to DMG contents
        shutil.copytree(app_path, dmg_contents / app_path.name)
        
        # Create Applications symbolic link
        applications_link = dmg_contents / "Applications"
        applications_link.symlink_to("/Applications")
        
        # Create temporary DMG
        temp_dmg = temp_path / "temp.dmg"
        
        # Create uncompressed DMG
        subprocess.run([
            "hdiutil", "create",
            "-srcfolder", str(dmg_contents),
            "-volname", volume_name,
            "-format", "UDRW",
            str(temp_dmg)
        ], check=True)
        
        # Get size of the DMG
        size_result = subprocess.run([
            "hdiutil", "imageinfo", str(temp_dmg)
        ], capture_output=True, text=True)
        
        # Create compressed DMG
        subprocess.run([
            "hdiutil", "convert", str(temp_dmg),
            "-format", "UDZO",
            "-imagekey", "zlib-level=9",
            "-o", str(output_path)
        ], check=True)
    
    print(f"DMG created at: {output_path}")


def build_standalone_dmg():
    """Build a standalone DMG with bundled Python runtime."""
    project_dir = Path(__file__).parent
    app_name = "Rama Hugging Face Downloader"
    app_bundle = project_dir / f"{app_name}.app"
    dmg_output = project_dir / f"{app_name}.dmg"
    volume_name = app_name
    
    # First, ensure the app is built
    if not app_bundle.exists():
        print("App bundle not found. Building app first...")
        subprocess.run([sys.executable, "build_app.py"], check=True)
    
    # Remove existing DMG if present
    if dmg_output.exists():
        dmg_output.unlink()
    
    print(f"Creating DMG: {dmg_output}")
    create_dmg(app_bundle, dmg_output, volume_name)
    
    print(f"\nDMG created successfully!")
    print(f"Location: {dmg_output}")
    print(f"To mount: open '{dmg_output}'")


if __name__ == "__main__":
    build_standalone_dmg()
