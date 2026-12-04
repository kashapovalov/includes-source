import logging, traceback, time, os

def worker(exchanger, name):
    exchange = exchanger[name]
    exchange['ready'].value = True
    handles = {}

    while True:
      try:
        id, task = exchange['requests'].get()
        path = task['path']
        for i in range(3):
            try:
                if path not in handles:
                    # Пишем в один активный файл - закрываем прежние дескрипторы,
                    # иначе они утекают при ротации логов
                    for old in list(handles.values()):
                        try:
                            old.close()
                        except Exception:
                            pass
                    handles.clear()
                    handles[path] = open(path, 'ab')
                f = handles[path]

                text = task['text']
                if not text.endswith("\n"):
                    text += "\n"
                os.write(f.fileno(), text.encode('utf-8'))
                break
            except Exception:
                logging.error( traceback.format_exc() )
                if path in handles:
                    try:
                        handles[path].close()
                    except Exception:
                        pass
                    del handles[path]
      except Exception:
        # Одна битая задача не должна убивать демон
        logging.error( traceback.format_exc() )
        time.sleep(1)
