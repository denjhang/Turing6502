from stream import *
import json
# This is a separate PC synthesis test. DQ still comes from RAM, phases held in PC.
def render(tag,n,fs):
    if tag=='pilot':return bytes(128+round(2*math.sin(math.tau*i/32)) for i in range(n))
    hz=[261.63,329.63,392.0]
    acc=[0,0,0]
    inc=[round(f*1048576/fs) for f in hz]
    result=bytearray()
    for i in range(n):
        for ch in range(3):acc[ch]=(acc[ch]+inc[ch])%1048576
        if tag.startswith('wave'):
            v=(wave[int(tag[4:])*32+(acc[0]>>15)]-7.5)/3.75
        elif tag.startswith('vol'):
            v=2*int(tag[3:])/15*math.sin(math.tau*acc[0]/1048576)
        elif tag.startswith('solo'):
            v=2*math.sin(math.tau*acc[int(tag[-1])]/1048576)
        elif tag=='mix':
            v=sum(math.sin(math.tau*a/1048576) for a in acc)*2/3
        elif tag=='tdm':
            v=2*math.sin(math.tau*acc[i%3]/1048576)
        else:raise ValueError(tag)
        result.append(128+round(v))
    return bytes(result)
def group(dev,tags,fs,n,delay):
    path=OUT/('music-'+str(time.time_ns()))
    manifest={'fs_design':fs,'delay':delay,'blocks':[]}
    tracks=[(tag,render(tag,n,fs)) for tag in tags]
    with capture(path.with_suffix('.wav')) as origin:
        time.sleep(.20)
        for tag,s in tracks:
            t,ts,raw=stream(dev,s,delay)
            manifest['blocks'].append(dict(tag=tag,start=t-origin,ends=ts,frames=len(s)))
            print(tag,len(s),round(len(s)/ts[-1],1),'host avg; longest 128-sample group (ms)',round(1000*max(b-a for a,b in zip([0]+ts,ts)),2),flush=True)
            path.with_suffix('.'+tag+'.bin').write_bytes(raw)
            assert send(dev,frame(128),2)==b'\x80\x80'
            time.sleep(.15)
        manifest['seconds']=time.perf_counter()-origin
    path.with_suffix('.json').write_text(json.dumps(manifest,indent=1))
if __name__=='__main__' and sys.argv[1:2]==['--page03-26']:
    with board() as dev:
        setup(dev)
        if sys.argv[2]=='pilot':group(dev,['pilot'],8192,24576,14)
        else:
            fs=float(sys.argv[3])
            groups={'levels':['vol0','vol5','vol10','vol15'],'bass':['wave0','wave1','wave2','wave3'],
                    'treble':['wave4','wave5','wave6','wave7'],'voices':['solo0','solo1','solo2','mix','tdm'],
                    'sustain':['solo0']}
            group(dev,groups[sys.argv[2]],fs,32768 if sys.argv[2]=='sustain' else 6144,14)
