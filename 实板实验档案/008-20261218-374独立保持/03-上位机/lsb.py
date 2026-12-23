from hold import *
if __name__=='__main__' and sys.argv[1:]==['--374-26']:
    with board() as dev:
        dev.setTimeouts(4000,4000)
        for pair in [(127,128),(128,129)]:
            result=take(dev,pair,16,10,'-AB-BA')
            if result=='short':result=take(dev,pair,16,10,'-AB-BA')
