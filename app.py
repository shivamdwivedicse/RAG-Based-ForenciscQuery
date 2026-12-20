# ZeroGPU Spaces need at least one @spaces.GPU function to start
try:
    import spaces

    @spaces.GPU
    def _gpu_placeholder():
        return 1
except ImportError:
    pass

import os
import uvicorn
from rag import load_documents, build_index, save_index

# Build the index on first start if it does not exist
if not os.path.exists("index"):
    chunks = load_documents("data")
    idx = build_index(chunks)
    save_index(idx, chunks, "index/")

os.makedirs("cache", exist_ok=True)
from server import app

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=7860)