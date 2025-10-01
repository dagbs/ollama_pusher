# Ollama Pusher

A tool to download GGUF models from Hugging Face and publish them to Ollama.

## Prerequisites

- Python 3.10+
- [Ollama](https://ollama.ai/) installed and running
- [Pipenv](https://pipenv.pypa.io/) for dependency management

## Installation

1. Clone the repository
2. Install dependencies:

   ```bash
   pipenv install
   ```

3. Set your Ollama username as an environment variable:
   ```bash
   export OLLAMA_REPO_OWNER=your_username
   ```

## Usage

### Publishing a Specific Quant (Default Mode)

To publish a single GGUF file from a Hugging Face repository:

```bash
pipenv run python main.py <repo_id> <filename.gguf>
```

**Example:**

```bash
pipenv run python main.py unsloth/Jan-nano-128k-GGUF Jan-nano-128k-Q4_K_M.gguf
```

This will:

1. Download only the specified GGUF file from Hugging Face
2. Fetch the model card (README) from HuggingFace and include it with the model
3. Automatically detect the quant type from the filename (e.g., `q4_k_m`)
4. Create a local Ollama model with the detected quant tag
5. Copy it to your namespace (e.g., `your_username/jan-nano-128k:q4_k_m`)
6. If the quant is in the default "latest" list, also tag as `:latest`
7. Push both tags to ollama.com
8. Clean up temporary files and local models

### Testing Before Publishing

There are several ways to test your model before pushing it to the registry:

#### Option 1: Skip Push Flag (Recommended)

Create the model locally without pushing to the registry:

```bash
pipenv run python main.py <repo_id> <filename> --skip-push
```

**Example:**

```bash
pipenv run python main.py unsloth/Jan-nano-128k-GGUF Jan-nano-128k-Q4_K_M.gguf --skip-push
```

This will:

- Download the GGUF file
- Create the model locally (e.g., `jan-nano-128k:q4_k_m`)
- Skip pushing to the registry
- Keep the model available for testing
- Provide instructions for manual pushing later

**Test the model:**

```bash
# Simple test
ollama run jan-nano-128k:q4_k_m "Write a haiku about coding"

# Interactive chat
ollama run jan-nano-128k:q4_k_m

# Check model info
ollama show jan-nano-128k:q4_k_m

# List all local models
ollama list
```

**Push manually after testing:**

```bash
ollama cp jan-nano-128k:q4_k_m mikestaub/jan-nano-128k:q4_k_m
ollama push mikestaub/jan-nano-128k:q4_k_m
ollama cp jan-nano-128k:q4_k_m mikestaub/jan-nano-128k:latest
ollama push mikestaub/jan-nano-128k:latest
```

#### Option 2: Interactive Mode

Use interactive mode to be prompted before pushing:

```bash
pipenv run python main.py <repo_id> <filename> --interactive
```

**Example:**

```bash
pipenv run python main.py unsloth/Jan-nano-128k-GGUF Jan-nano-128k-Q4_K_M.gguf --interactive
```

After the model is created, you'll be prompted:

```
=== Model created successfully! ===
You can test the model with: ollama run jan-nano-128k:q4_k_m

Do you want to push to the registry now? (y/n):
```

This gives you a chance to test the model in another terminal before deciding to push.

#### Option 3: Manual Testing During Script Execution

While the script is running (before it pushes), you can open another terminal and test the model. However, this requires quick action and is not recommended. Use `--skip-push` or `--interactive` instead.

### Advanced Options

You can specify additional parameters:

```bash
pipenv run python main.py <repo_id> <filename> [quant] [latest] [pre_clean] [post_clean] [deep_clean] [skip_push] [interactive]
```

**Parameters:**

- `repo_id`: Hugging Face repository ID (e.g., `unsloth/Jan-nano-128k-GGUF`)
- `filename`: GGUF filename to download (e.g., `Jan-nano-128k-Q4_K_M.gguf`)
- `quant` (optional): Override the quant tag (default: auto-detected from filename)
- `latest` (optional): Force tag as latest (default: auto-determined)
- `pre_clean` (optional): Clean before processing (default: True)
- `post_clean` (optional): Clean after processing (default: True)
- `deep_clean` (optional): Deep clean including remote models (default: False)
- `skip_push` (optional): Skip pushing to registry (default: False)
- `interactive` (optional): Prompt before pushing (default: False)

**Example with options:**

```bash
pipenv run python main.py unsloth/Jan-nano-128k-GGUF Jan-nano-128k-Q4_K_M.gguf q4_k_m True False True False True False
```

### Bulk Processing (Commented Out)

The script originally supported bulk processing of entire repositories. To enable this mode:

1. Edit `main.py` and change the last line from:

   ```python
   do_quant(*sys.argv[1:])
   ```

   to:

   ```python
   do_repo(*sys.argv[1:])
   ```

2. Run with just the repository ID:
   ```bash
   pipenv run python main.py dagbs/TinyDolphin-2.8-1.1b-GGUF
   ```

## Including Model Documentation

By default, the tool automatically fetches the model card (README.md) from HuggingFace and includes it with your Ollama model. This provides users with important information about the model when they run `ollama show <model>`.

### What's Included

The README includes:

- Model name and quantization type
- Link to the original HuggingFace repository
- Original filename
- First 2000 characters of the HuggingFace model card
- Link to full documentation

### Viewing the README

After publishing, users can view the model information:

```bash
ollama show mikestaub/jan-nano-128k:q4_k_m
```

### Disabling README

If you don't want to include the README:

```bash
pipenv run python main.py unsloth/Jan-nano-128k-GGUF Jan-nano-128k-Q4_K_M.gguf --no-readme
```

## How It Works

1. **Download**: Uses `huggingface-hub` to download the specified GGUF file
2. **Fetch README**: Downloads the model card from HuggingFace (unless `--no-readme` is used)
3. **Create Modelfile**: Generates a Modelfile with the ChatML template, parameters, and README
4. **Create Model**: Uses Ollama CLI to create the model from the GGUF file
5. **Copy & Tag**: Copies the model to your namespace with appropriate tags
6. **Push**: Uploads the model to ollama.com
7. **Cleanup**: Removes temporary files and local models (configurable)

## Templates

The tool uses the ChatML template by default (located in `template/chatml.txt`). You can modify this template or add new ones as needed.

## Configuration

### Default "Latest" Quants

The following quants are automatically tagged as `:latest`:

- q4_k_m
- q4_k_s
- q5_k_m
- q5_k_s
- q6_k
- q8_0

These are defined in the `LATEST_DEFAULT` list in `main.py`.

### Cleanup Behavior

- `CLEAN_DEFAULT = True`: Removes temporary files after processing
- `DEEP_CLEAN_DEFAULT = False`: Keeps models in your Ollama namespace after pushing

## Troubleshooting

### "neither 'from' or 'files' was specified" error

This error occurred with older versions of the ollama Python SDK. Make sure you have version 0.6.0 or later:

```bash
pipenv update ollama
```

### Model creation fails

Ensure:

1. Ollama is running (`ollama serve`)
2. The GGUF file path is correct
3. You have sufficient disk space

### Authentication errors when pushing

Make sure you're logged in to Ollama:

```bash
ollama login
```

## License

See the repository license file for details.
