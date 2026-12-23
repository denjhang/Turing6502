import play,host,time
from capture import capture
def run(tx,*args):
    with capture(play.root/'BWV883-S11A-Saw.wav') as pos:
        play.program(tx,*args)
        time.sleep(.35)
if __name__=='__main__':
    host.bench=run
    host.main()
