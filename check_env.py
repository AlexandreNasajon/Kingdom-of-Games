
try:
    import torch
    print(f"Torch version: {torch.__version__}")
except ImportError:
    print("Torch NOT installed")

try:
    import alphago_net
    print("alphago_net imported successfully")
except ImportError as e:
    print(f"alphago_net import failed: {e}")
except Exception as e:
    print(f"alphago_net failed with error: {e}")
