import argparse
import threading
import signal
from waitress import create_server
from bank import create_app
from local_services import create_service

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=5000)
    parser.add_argument('--playground-port', type=int, default=5001)
    parser.add_argument('--bank-only', action='store_true', help='Only start the bank service')
    parser.add_argument('--receipt-port',type=int,default=5202)
    parser.add_argument('--internal-port',type=int,default=5203)
    args = parser.parse_args()
    app = create_app()
    ports=[args.port,args.receipt_port,args.internal_port]+([] if args.bank_only else [args.playground_port])
    if len(set(ports))!=len(ports):raise SystemExit('All local service ports must be distinct.')
    app.config.update(LOCAL_RECEIPT_PORT=args.receipt_port,LOCAL_REPORT_PORT=args.internal_port)
    server = create_server(app, host=args.host, port=args.port, threads=8)
    auxiliary=[]
    try:
        for kind,port in [('receipt',args.receipt_port),('report',args.internal_port)]:
            application=create_service(kind,app.config['LOCAL_SERVICE_DATABASE'],app.config['LOCAL_SERVICE_TOKEN'])
            auxiliary.append(create_server(application,host='127.0.0.1',port=port,threads=4))
    except Exception:
        server.close()
        for service in auxiliary:service.close()
        raise
    playground = None
    if not args.bank_only:
        from attacker import app as attacker_app
        from bank.endpoints import endpoints
        def endpoint_provider():
            with app.app_context():
                return endpoints()['bank']
        attacker_app.config['ENDPOINT_PROVIDER'] = endpoint_provider
        try:
            playground = create_server(attacker_app, host=args.host, port=args.playground_port, threads=4)
        except OSError:
            server.close()
            for service in auxiliary:service.close()
            raise SystemExit('Playground port is occupied. Stop attacker.py or use --playground-port PORT.')
        threading.Thread(target=playground.run, daemon=True).start()
    for service in auxiliary:threading.Thread(target=service.run,daemon=True).start()
    print(f'DemoBank is running: {app.config["BANK_ORIGIN"]}', flush=True)
    print(f'Listening on {args.host}:{args.port}. Keep this terminal open; press Ctrl+C to stop.', flush=True)
    if playground:
        print(f'Payload playground: {app.config["PLAYGROUND_URL"]}', flush=True)
    print(f'Receipt HTTP service: http://127.0.0.1:{args.receipt_port}/health',flush=True)
    print(f'Internal demo HTTP service: http://127.0.0.1:{args.internal_port}/health',flush=True)
    def stop(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    try:
        server.run()
    except KeyboardInterrupt:
        pass
    finally:
        server.close()
        if playground:
            playground.close()
        for service in auxiliary:service.close()
