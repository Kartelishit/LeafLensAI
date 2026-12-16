# LeafLensAI local test build

A premium, interactive plant-health workspace with the trained LeafLensAI classifier, independent image verification, Gemini-assisted care guidance and a connected Plant Buddy.

## Start everything with one command

1. Keep the existing project `.env` at the project root and confirm it contains your private Gemini key:

   ```env
   GEMINI_API_KEY=your_key_here
   GEMINI_MODEL=gemini-3.6-flash
   ```

2. Do not put the key in `frontend/.env`, a `VITE_` variable, or React code. It stays server-side in the root `.env`.

3. From `~/LeafLensAI/frontend`, run:

   ```bash
   npm install
   npm run dev
   ```

   `npm run dev` automatically starts the local FastAPI service using `../.venv/bin/python`, waits for `/health`, and then starts Vite. You no longer need a second Terminal or a separate Uvicorn command. Press `Ctrl+C` once to stop both.

The local model file must already exist at `models/mobilenetv2_v3_finetune/best_model.keras` and the class map at `models/mobilenetv2_v3/class_indices.json`. These large/private model assets are intentionally not included in this update package.

## Product behaviour

- The trained LeafLensAI model runs first on every uploaded image.
- An independent visual check examines the original image and compares plant identity and visible symptoms with the classifier result.
- Disease-specific care instructions appear only when the checks agree sufficiently.
- On disagreement or uncertainty, the app explains the mismatch and asks for a better photo rather than inventing a treatment.
- If the external analysis service is unavailable, the app silently falls back to the classifier's top prediction, clearly marked as unverified. Provider errors are kept out of user-facing screens.
- Scan reports and history are saved locally in the browser. Plant collection and chat history also persist locally.
- Recent scan history can reopen the stored report; older entries without saved reports show a note asking for a fresh scan.

## Important

This is a local prototype/testing setup. The launcher still starts the model service in the background, but it does it automatically. The Python process is required because the current trained `.keras` model runs in TensorFlow on the backend; it has not been converted to browser inference. The Gemini key is not embedded in public client code.

Static syntax checks are not a substitute for testing on your Mac with your model files, API key and sample images.
