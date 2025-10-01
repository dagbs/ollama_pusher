import os
import shutil
import sys
import ollama
from modelfile import Template
from huggingface_hub import hf_hub_download, HfFileSystem

# https://github.com/ollama/ollama/blob/main/docs/import.md#publishing-your-model-optional--early-alpha
# OLLAMA_REPO_OWNER is your username on ollama.com
# you need to have your ollama public key added to your ollama account to be able to publish models
OLLAMA_REPO_OWNER = 'dagbs'

# CLEAN_DEFAULT will remove the build directory and the model directory before building a new one as well as cleaning up post publish
# this happens on every quant
CLEAN_DEFAULT = True

# DEEP_CLEAN_DEFAULT will remove the models from your local ollama instance after it has been published
DEEP_CLEAN_DEFAULT = True

# probably want to remove this or increase to a much larger number for bigger models
# this version of the script doesn't support split files which happens if a model is bigger than 50GB
# this means this is not a perfect solution but hopefully it will work for most models
MAX_FILESIZE_GB = 50


fs = HfFileSystem()

def do_repo(repo_id, *args):
    for file in fs.ls(repo_id, detail=True):
        filename = file['name'].rsplit('/', 1)[1]
        if len(file['name'].replace(repo_id, '').replace(filename, '').replace('/', '')) > 0:
            print(f"Skipping {file['name']} because it is in a folder")
            continue

        if file['size'] > MAX_FILESIZE_GB * 1024**3:
            print(f"Skipping {file['name']} because it's too large")
            continue

        if not filename.endswith('.gguf'):
            print(f"Skipping {file['name']} because it's not a .gguf file")
            continue
        
        try:
            do_quant(repo_id, filename)
        except Exception as e:
            print(f"Skipping {file['name']} because of error: {e}")
            

def _get_quant_from_filename(filename):
    filename = filename.lower()    
    if filename.endswith('.gguf'):
        if '-iq' in filename:
            return filename[filename.rfind('iq'):].split('.')[0]
        elif '-f' in filename:
            return filename[filename.rfind('f'):].split('.')[0]
        else:
            return filename[filename.rfind('q'):].split('.')[0]
    else:
        raise ValueError("Invalid model file name")

def do_quant(repo_id, filename, quant=None, latest=None, pre_clean=CLEAN_DEFAULT, post_clean=CLEAN_DEFAULT, deep_clean=DEEP_CLEAN_DEFAULT, skip_push=False, interactive=False, include_readme=True):
    if quant is None:
        quant = _get_quant_from_filename(filename).lower()
    else:
        quant = quant.lower()

    # default of latest?
    if latest is None:
        latest = quant == 'q4_0' or quant == 'q4_k' or quant == 'q4_k_m'
    else:
        latest = bool(latest)
    pre_clean = bool(pre_clean)
    post_clean = bool(post_clean)
    skip_push = bool(skip_push) if skip_push else False
    interactive = bool(interactive) if interactive else False
    include_readme = bool(include_readme) if include_readme is not None else True

    ## WHAT DO WE HAVE?!?
    model_name = repo_id.split('/')[1].lower().replace('-gguf', '')
    model_name_with_namespace = OLLAMA_REPO_OWNER + '/' + model_name
    print('model_name> ' + model_name_with_namespace + ':' + quant)

    # create build folder if it doesnt exist
    if not os.path.exists('build'):
        os.makedirs('build')
    
    if pre_clean and os.path.exists('build'):
        shutil.rmtree('build', ignore_errors=True)

    if not os.path.exists(os.path.join('build', filename)):
        print('downloading...')
        try:
            hf_hub_download(repo_id, filename, local_dir='build')
        except Exception as e:
            raise Exception('file not available?')
    modelfile = Template()
    modelfile.use_template('chatml')

    print('creating...')
    # Use absolute path for the GGUF file
    model_path = os.path.abspath(os.path.join('build', filename))

    # Create a temporary Modelfile
    modelfile = Template()
    modelfile.set_model(model_path)
    modelfile.use_template('chatml')

    # Add README from HuggingFace model card if requested
    if include_readme:
        try:
            print('fetching model card from HuggingFace...')
            readme_path = hf_hub_download(repo_id=repo_id, filename='README.md', local_dir='build', local_dir_use_symlinks=False)
            with open(readme_path, 'r', encoding='utf-8') as f:
                readme_content = f.read()

            # Create a concise description for the model
            model_description = f"""# {model_name.title()} - {quant.upper()}

This model was imported from HuggingFace: https://huggingface.co/{repo_id}

Quantization: {quant.upper()}
Original file: {filename}

---

{readme_content[:2000]}{'...' if len(readme_content) > 2000 else ''}

For full documentation, visit: https://huggingface.co/{repo_id}
"""
            modelfile.set_readme(model_description)
            print('✓ model card added')
        except Exception as e:
            print(f'⚠ could not fetch model card: {e}')
            # Continue without README

    modelfile_path = os.path.join('build', 'Modelfile')
    with open(modelfile_path, 'w') as f:
        f.write(modelfile.get())

    # Use subprocess to call ollama CLI since the Python SDK doesn't support local GGUF files well
    import subprocess
    result = subprocess.run(
        ['ollama', 'create', model_name + ':' + quant, '-f', modelfile_path],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        raise Exception(f'Failed to create model: {result.stderr}')

    print(result.stdout)

    # Interactive mode: ask user if they want to test before pushing
    if interactive and not skip_push:
        print('\n=== Model created successfully! ===')
        print(f'You can test the model with: ollama run {model_name}:{quant}')
        response = input('\nDo you want to push to the registry now? (y/n): ').strip().lower()
        if response != 'y' and response != 'yes':
            skip_push = True
            print('\nSkipping push. To push later, run:')
            print(f'  ollama cp {model_name}:{quant} {model_name_with_namespace}:{quant}')
            print(f'  ollama push {model_name_with_namespace}:{quant}')
            if latest:
                print(f'  ollama cp {model_name}:{quant} {model_name_with_namespace}:latest')
                print(f'  ollama push {model_name_with_namespace}:latest')

    if skip_push:
        if not interactive:  # Only print if not already printed in interactive mode
            print('\n=== Model created successfully! ===')
            print(f'Test the model locally with:')
            print(f'  ollama run {model_name}:{quant}')
            print(f'\nTo push to registry later, run:')
            print(f'  ollama cp {model_name}:{quant} {model_name_with_namespace}:{quant}')
            print(f'  ollama push {model_name_with_namespace}:{quant}')
            if latest:
                print(f'  ollama cp {model_name}:{quant} {model_name_with_namespace}:latest')
                print(f'  ollama push {model_name_with_namespace}:latest')
            print('===================================\n')
    else:
        print('copying...')
        try:
            ollama.copy(source=model_name + ':' + quant, destination=model_name_with_namespace + ':' + quant)
        except Exception as e:
            if 'already exists' in str(e):
                print('already exists?')
            else:
                raise Exception(str(e))

        if latest:
            try:
                ollama.copy(source=model_name + ':' + quant, destination=model_name_with_namespace + ':latest')
            except Exception as e:
                if 'already exists' in str(e):
                    print('already exists?')
                else:
                    raise Exception(str(e))

        print('uploading...')
        last_status = ''
        for res in ollama.push(model_name_with_namespace + ':' + quant, stream=True):
            if last_status != res['status']:
                print(res['status'])
                last_status = res['status']

        if latest:
            last_status = ''
            for res in ollama.push(model_name_with_namespace + ':latest', stream=True):
                if last_status != res['status']:
                    print(res['status'])
                    last_status = res['status']

    if post_clean:
        # Only delete local models if we pushed them (not in skip_push mode)
        if not skip_push:
            print('deleting local temporary models...')
            res = ollama.delete(model=model_name  +  ':'  + quant)
            print(res)

            if latest:
                try:
                    res = ollama.delete(model=model_name_with_namespace + ':latest')
                    print(res)
                except Exception as e:
                    print(str(e))

            if deep_clean:
                try:
                    res = ollama.delete(model=model_name_with_namespace +  ':'  + quant)
                    print(res)
                except Exception as e:
                    print(str(e))

        print('deleting temporary files...')
        shutil.rmtree('build', ignore_errors=True)

    print('done!')

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description='Download GGUF models from Hugging Face and publish to Ollama',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  # Basic usage - auto-detect quant and push to registry
  python main.py unsloth/Jan-nano-128k-GGUF Jan-nano-128k-Q4_K_M.gguf

  # Test locally without pushing
  python main.py unsloth/Jan-nano-128k-GGUF Jan-nano-128k-Q4_K_M.gguf --skip-push

  # Interactive mode - prompt before pushing
  python main.py unsloth/Jan-nano-128k-GGUF Jan-nano-128k-Q4_K_M.gguf --interactive
        '''
    )

    parser.add_argument('repo_id', help='Hugging Face repository ID (e.g., unsloth/Jan-nano-128k-GGUF)')
    parser.add_argument('filename', help='GGUF filename to download (e.g., Jan-nano-128k-Q4_K_M.gguf)')
    parser.add_argument('--quant', default=None, help='Override quant tag (default: auto-detect from filename)')
    parser.add_argument('--latest', type=lambda x: x.lower() in ['true', '1', 'yes'], default=None,
                        help='Force tag as latest (default: auto-determined)')
    parser.add_argument('--pre-clean', type=lambda x: x.lower() in ['true', '1', 'yes'], default=CLEAN_DEFAULT,
                        help=f'Clean before processing (default: {CLEAN_DEFAULT})')
    parser.add_argument('--post-clean', type=lambda x: x.lower() in ['true', '1', 'yes'], default=CLEAN_DEFAULT,
                        help=f'Clean after processing (default: {CLEAN_DEFAULT})')
    parser.add_argument('--deep-clean', type=lambda x: x.lower() in ['true', '1', 'yes'], default=DEEP_CLEAN_DEFAULT,
                        help=f'Deep clean including remote models (default: {DEEP_CLEAN_DEFAULT})')
    parser.add_argument('--skip-push', action='store_true',
                        help='Skip pushing to registry (create model locally only)')
    parser.add_argument('--interactive', action='store_true',
                        help='Prompt before pushing to registry')
    parser.add_argument('--no-readme', action='store_true',
                        help='Do not include HuggingFace model card as README')

    args = parser.parse_args()

    do_quant(
        args.repo_id,
        args.filename,
        quant=args.quant,
        latest=args.latest,
        pre_clean=args.pre_clean,
        post_clean=args.post_clean,
        deep_clean=args.deep_clean,
        skip_push=args.skip_push,
        interactive=args.interactive,
        include_readme=not args.no_readme
    )

    # BULK OPTION / CONVERT ENTIRE REPO, FILE-BY-FILE (COMMENTED OUT)
    # downloads entire `https://huggingface.co/dagbs/TinyDolphin-2.8-1.1b-GGUF` repo, file-by-file, builds modefile for it, and publishes to ollama
    # python main.py dagbs/TinyDolphin-2.8-1.1b-GGUF
    # do_repo(*sys.argv[1:])