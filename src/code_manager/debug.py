import datetime

def append_text_to_file(file_path, text_to_append):
    now = datetime.datetime.now()
    try:
        with open(file_path, 'a') as file:
            file.write(str(now) + ": " + text_to_append + '\n')
    except Exception as e:
        print(f"Error: {e}", flush=True)
def log(text):
    append_text_to_file("log.txt", text)


