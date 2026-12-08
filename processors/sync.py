import json
import logging
import os
import subprocess
import threading
import time
from os.path import join

from processors.tools.globals import global_config


def worker(exchanger, name, args):

    service = args['service']
    path = args['path']

    try:
        from setproctitle import setproctitle
        setproctitle(f"{service}: {name}")
    except Exception: pass

    params = global_config['cluster']
    servers = params['nodes']

    if os.path.isfile(params['logfile']):
        os.unlink(params['logfile'])

    if os.path.isfile(params['statusFile']):
        os.unlink(params['statusFile'])

    p = subprocess.Popen(['ip','addr'], stdout=subprocess.PIPE)
    ipAddr = str(p.communicate()[0])

    for i in range(len(servers)-1,-1,-1):
        if servers[i] in ipAddr:
            del servers[i]

    if not len(servers):
        logging.info('Синхронизация серверов не требуется')
        exchanger[name]['ready'].value = True
        return None

    conf_path = join('/tmp', service, 'lsyncd.lua')
    os.makedirs(os.path.dirname(conf_path), exist_ok=True)
    with open(conf_path,'w') as conf:
        conf.write("settings {\n")
        conf.write(f'    logfile = "{params["logfile"]}",\n')
        conf.write(f'    statusFile = "{params["statusFile"]}",\n')
        conf.write("    nodaemon = true,\n")
        conf.write("    maxProcesses = 1\n")
        conf.write("}\n\n")

        for server in servers:
            conf.write("sync {\n")
            conf.write("    default.rsyncssh,\n")
            conf.write(f'    source = "{path}",\n')
            conf.write(f'    targetdir = "{path}",\n')
            conf.write(f'    host = "{server}",\n')
            conf.write("    rsync = {\n")
            conf.write("    }\n")
            conf.write("}\n\n")
        conf.close()

    # Пробуем запустить синхронизацию
    def spawn():
        return subprocess.Popen(['lsyncd', '-nodaemon', conf_path],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def drain(pipe):
        # stdout нужно читать постоянно: переполнение PIPE иначе заблокирует lsyncd
        try:
            for line in iter(pipe.readline, b''):
                logging.warning('lsyncd: %s', line.decode(errors='replace').rstrip())
        except Exception:
            pass

    try:
        p = spawn()
        time.sleep(3)
        if p.poll() is not None:
            output = (p.stdout.read() if p.stdout else b'').decode(errors='replace').strip()
            logging.error('Ошибка запуска lsyncd (код %s, конфиг %s): %s. Подробности: %s', p.returncode, conf_path, output or 'нет вывода', params['logfile'],)
            return None
    except Exception:
        logging.exception('Ошибка запуска lsyncd (конфиг %s)', conf_path)
        return None

    exchanger[name]['ready'].value = True
    logging.info('lsyncd запущен (конфиг %s)', conf_path)
    threading.Thread(target=drain, args=(p.stdout,), daemon=True).start()

    # Смерть lsyncd после старта не должна оставлять кластер без синхронизации
    while True:
        time.sleep(5.0)
        rc = p.poll()
        if rc is None:
            continue
        logging.error('lsyncd завершился (код %s, конфиг %s), перезапускаю. Подробности: %s', rc, conf_path, params['logfile'])
        try:
            p = spawn()
            threading.Thread(target=drain, args=(p.stdout,), daemon=True).start()
        except Exception:
            logging.exception('Не удалось перезапустить lsyncd (конфиг %s)', conf_path)
            time.sleep(10.0)
