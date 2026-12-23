import gain,cycle,sys
if __name__=='__main__' and sys.argv[1:]==['--page03-26']:
    with cycle.board() as dev:
        cycle.setup(dev)
        dev.setTimeouts(8000,8000)
        for j,m in enumerate([128,128,160,152,144,128]):
            def get():
                return gain.levels(dev) if j<2 else cycle.cycle(dev,m)
            r=get()
            if r is None:r=get()
            if r is None or (r if j<2 else r[0])>29500: break
