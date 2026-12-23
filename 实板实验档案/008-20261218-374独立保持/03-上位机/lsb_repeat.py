from hold import *
if __name__=='__main__' and sys.argv[1:]==['--374-26']:
    with board() as dev:
        dev.setTimeouts(4000,4000)
        for ka,kb in [(8,5*4),(20,8),(16,10)]:
            result=take(dev,(128,129),ka,kb,'-BA-AB')
            if result=='short':result=take(dev,(128,129),ka,kb,'-BA-AB')
