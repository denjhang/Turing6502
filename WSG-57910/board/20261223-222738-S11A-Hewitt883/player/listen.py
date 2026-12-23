import play,host,time,ode
from capture import capture
def run(tx,*args):
    path=ode.root/('A-saw' if ode.reference else 'B-piano')
    path.mkdir(exist_ok=False)
    play.root=path
    with capture(path/'Hewitt883.wav') as pos:
        play.program(tx,*args)
        time.sleep(.35)
if __name__=='__main__':
    host.bench=run
    host.main()
