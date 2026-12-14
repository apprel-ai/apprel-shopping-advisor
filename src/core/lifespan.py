import gc
import json
import time
import torch
from contextlib import asynccontextmanager
from fastapi import FastAPI
import firebase_admin
from firebase_admin import credentials
from src.core.config import settings
from src.search.engine import search_engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager for startup and shutdown events."""
    # --- STARTUP PHASE ---
    start_time = time.time()
    mode = "DEBUG" if settings.DEBUG else "PRODUCTION"
    print(f"[INFO] Starting Application Infrastructure version {settings.API_VERSION} in {mode} mode.")

    # Initialize Firebase (if not already initialized)
    if not firebase_admin._apps:
        try:
            if not settings.FIREBASE_CREDENTIALS:
                raise ValueError("[ERROR] Firebase credentials not found in environment")

            # Initialize with credentials
            cred = credentials.Certificate(json.loads(settings.FIREBASE_CREDENTIALS))
            firebase_admin.initialize_app(cred, {
                "storageBucket": settings.FIREBASE_STORAGE_BUCKET,
                "databaseURL": settings.FIREBASE_DATABASE_URL
            })
            print("[DEBUG] Firebase initialized.")
        except Exception as e:
            print(f"[ERROR] Firebase initialization failed: {e}")
            raise RuntimeError("[ERROR] Firebase initialization failed")

    # Optimize PyTorch settings for GPU if available
    print(f"[DEBUG] Current PyTorch device: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'}")
    if torch.cuda.is_available():
        torch.backends.cudnn.benchmark = True
        torch.backends.cuda.matmul.allow_tf32 = True
        print("[DEBUG] PyTorch CUDA optimizations enabled.")
    else:
        print("[DEBUG] PyTorch CUDA is not available, running on CPU.")

    set_time = time.time()
    await search_engine.initialize()
    print(f"[DEBUG] Similarity Search Engine initialized in {time.time() - set_time:.2f}s.")

    print(f"[INFO] Application started up in {time.time() - start_time:.2f}s.")

    yield  # Application started

    # --- SHUTDOWN PHASE ---
    print("[INFO] Shutting down application...")

    # Clear GPU/CPU Memory
    # Critical for PyTorch to release VRAM back to the OS
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        print("[DEBUG] PyTorch GPU memory cache cleared.")

    # Close search engine resources (e.g. database connections)
    await search_engine.close()
    print("[DEBUG] Search engine resources released.")

    # Force Final Garbage Collection
    gc.collect()
    print("[DEBUG] Memory cleanup complete.")

    print("[INFO] Application shutdown complete.")
