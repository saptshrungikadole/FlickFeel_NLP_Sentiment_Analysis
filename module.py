"""
module.py - FlickFeel one-click installer
Run: python module.py
"""
import subprocess, sys, os

PACKAGES = ["streamlit", "torch", "transformers"]

print("\n╔══════════════════════════════════════════╗")
print("║   🎬  FlickFeel — Setup & Launcher       ║")
print("╚══════════════════════════════════════════╝\n")

# Delete broken sentiment_model folder if it exists
if os.path.exists("sentiment_model"):
    import shutil
    shutil.rmtree("sentiment_model")
    print("🗑️  Removed old sentiment_model folder\n")

print("📦 Installing packages...\n")
for pkg in PACKAGES:
    print(f"  Installing {pkg} ...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", pkg, "-q"])
    print(f"  ✅  {pkg} ready")

print("\n✅  Setup complete!")
print("\n🎬 Launching FlickFeel at http://localhost:8501 ...\n")
print("   NOTE: Model downloads automatically on first load (~250MB)\n")
subprocess.run([sys.executable, "-m", "streamlit", "run", "app2.py"])
