import os
import spaces          # must be imported before torch / rag
import gradio as gr
import uvicorn
from fastapi import FastAPI
from rag import load_documents, build_index, save_index

# ZeroGPU needs one @spaces.GPU function inside a Gradio app
@spaces.GPU
def ping():
    return "ForensicQuery is running"

with gr.Blocks() as demo:
    gr.Markdown("ForensicQuery backend")
    out = gr.Textbox()
    gr.Button("Ping").click(ping, None, out)

# Build the index on first start
if not os.path.exists("index"):
    chunks = load_documents("data")
    idx = build_index(chunks)
    save_index(idx, chunks, "index/")
os.makedirs("cache", exist_ok=True)

from server import app as forensic_app

outer = FastAPI()
outer = gr.mount_gradio_app(outer, demo, path="/gradio")  # first, so it is not hidden
outer.mount("/", forensic_app)                            # your app and UI at "/"

app = outer

if __name__ == "__main__":
    uvicorn.run(outer, host="0.0.0.0", port=7860)