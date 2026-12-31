from pathlib import Path
import subprocess as sp
import json
import math
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
os.chdir(Path(__file__).parent)
w=Path('work')
w.mkdir(exist_ok=True)
scenes=[s.splitlines() for s in Path('script.txt').read_text().strip().split('\n\n')]
rate=44100
fps=24
lengths=[]
sounds=[]
for i,(_,speech) in enumerate(scenes,1):
    raw=w/f'{i}.raw'
    if not raw.exists():
        sp.run(['say','-v','Samantha','-r','156','-o',str(w/f'{i}.aiff'),speech],check=True)
        sp.run(['ffmpeg','-loglevel','error','-i',str(w/f'{i}.aiff'),'-ar','44100','-f','f32le',str(raw)],check=True)
    voice=np.fromfile(raw,dtype='f')
    assert abs(voice).max()>.01
    frames=math.ceil((len(voice)/rate+1.25)*fps/2)*2
    lengths.append(frames)
    n=frames*rate//fps
    track=np.zeros(n)
    start=int(.45*rate)
    track[start:start+len(voice)]=voice*.78/abs(voice).max()
    sounds.append(track)
mix=np.concatenate(sounds)
t=np.arange(4*rate)/rate
for k,pos in enumerate(range(0,len(mix),int(rate*.72))):
    chord=[[38,57,62,64,69,62,57,64],[34,53,60,62,65,60,53,62],[41,57,60,67,69,60,57,67],[36,55,59,62,67,59,55,62]][k//8%4]
    a=2*np.pi*440*2**((chord[k%8]-69)/12)*t
    note=(np.sin(a)+.21*np.sin(2.001*a)+.08*np.sin(3*a))*np.exp(-1.6*t)*(1-np.exp(-28*t))
    part=mix[pos:pos+len(t)]
    part+=note[:len(part)]*(.034 if k%8==0 else .015)
mix[-rate*2:]*=np.linspace(1,0,rate*2)
mix.astype('f').tofile(w/'mix.raw')
print('seconds',sum(lengths)/fps,flush=True)
paper='#F2EDE9'
ink='#302723'
rose='#DBB7B6'
berry='#854853'
mono='Courier New Bold'
serif='Georgia Italic'
bold='Arial Bold'
def label(x,y,s,size,font=bold,color=None,limit=1700):
    f=ImageFont.truetype('/System/Library/Fonts/Supplemental/'+font+'.ttf',size)
    assert d.textlength(s,font=f)<=limit,(s,d.textlength(s,font=f))
    d.text((x,y),s,font=f,fill=color or fg,anchor='lt')
def box(x,y,b,h,c,r=24):
    d.rounded_rectangle((x,y,x+b,y+h),r,c)
def line(x,y,x2,y2,c,width=3):
    d.line((x,y,x2,y2),fill=c,width=width)
def stage(time):
    layers.append((time,im.copy()))
cards={
2:[('01   COORDINATOR','Request','Create a workspace'),('02   DOCKER','Run','Build and collect files'),('03   COORDINATOR','Remove','Delete the workspace')],
3:[('A   NORMAL EXIT','ID absent','After explicit removal'),('B   CRASH','ID present','Two seconds later')],
4:[('01   ADAPTER','Docker','Same interface'),('02   INPUT','Python','Fixed code and image'),('03   CONTROL','Fresh start','One container per pair')],
7:[('01   SOLEN','4 classes','Java 17  /  offline'),('02   GRADLE','Clean build','Compile twice per pair'),('03   JVM','Run JAR','Time separately')],
9:[('01   RESET','Build output','Cleaned before each build'),('02   RETAINED','Local state','Gradle home persists')],
10:[('T + 0 s','Crash','Coordinator stops'),('T + 2 s','Inspect','Look up the same ID'),('AFTER CHECK','Remove','Observer takes over')],
12:[('NORMAL','20','Explicit removals'),('INTERRUPTED','+ 3','Observer cleanups'),('TOTAL','= 23','Completed trials')],
13:[('01   CREATE','Set expiry','Record a deadline'),('02   RECOVER','Check IDs','Independent process'),('03   CLEAN UP','Remove','Expired sessions only')],
14:[('RECOVERY','How long?','Time until ID is absent'),('CORRECTNESS','Still active?','Keep live sessions intact'),('OVERHEAD','At what cost?','Compare startup times')]}
notes=['Ivan Bodnar    /    Personal experiment    /    Ampoule','The coordinator sends the final removal request.','Two predictions. One observable signal — the container ID.','Docker Desktop   /   Apple silicon   /   No live model calls','20 of 20 container IDs were absent after removal.','Workspace ready in 104 ms at the median.','20 fresh containers   /   40 builds   /   Build cache disabled','All 20 second builds finished sooner.','Fixed order limits what I can say about the cause.','The observer checks before it cleans up.','An ID tells us the container exists. The process state is unknown.','A completed trial can reveal a recovery failure.','Also enforce command deadlines in the sandbox manager.','One machine and three crashes limit the conclusion.','Ivan Bodnar    /    Ampoule    /    Docker baseline']
def scene(i,title):
    global im,d,fg,layers
    dark=i in (1,3,6,10,11,15)
    fg=paper if dark else ink
    accent=rose if dark else berry
    bg=ink if dark else paper
    im=Image.new('RGB',(1920,1080),bg)
    d=ImageDraw.Draw(im)
    layers=[]
    label(104,72,'AMPOULE   /   '+['PERSONAL EXPERIMENT','ARCHITECT','HYPOTHESES','METHOD','PYTHON','PYTHON   /   PAIRED TIMES','JAVA','JAVA   /   PAIRED TIMES','LIMITATIONS','CRASH TEST','OBSERVATION','INTERPRETATION','PROPOSAL','NEXT EXPERIMENT','REFLECTION'][i-1],31,mono,accent)
    label(1630,72,f'{i:02} / 15',31,mono)
    line(104,140,1816,140,fg,2)
    if i in (1,15):
        label(100,313,'Who cleans up',127)
        label(100,478,'after a crash?',125,serif,rose)
        stage(0)
        for j in range(5):
            x=1240+j*44
            y=300+j*39
            d.rounded_rectangle((x,y,x+328,y+328),85,fill=ink,outline=rose,width=5)
            stage(.5+j*.28)
        label(1466,618,'ID',78,mono,rose)
        stage(2.1)
        if i==15:
            label(105,740,'Cleanup must survive the coordinator.',61,bold)
            stage(4)
    else:
        label(100,206,title,100)
        stage(0)
        if i in cards:
            row=cards[i]
            step=1740//len(row)
            for j,(tag,name,detail) in enumerate(row):
                x=104+step*j
                c=[('#DAD6D4',ink),('#C9BEBF',ink),(rose,ink)][j]
                box(x,423,step-28,370,c[0])
                label(x+36,474,tag,31,mono,berry,step-90)
                label(x+36,573,name,72,bold,ink,step-90)
                label(x+36,703,detail,38,'Arial',ink,step-90)
                stage(.65+j*lengths[i-1]/fps*.265)
        elif i in (5,11):
            n=20 if i==5 else 3
            label(106,432,str(n)+' / '+str(n),182,serif,accent)
            label(112,697,'IDs absent' if i==5 else 'IDs present at 2 s',51)
            stage(.7)
            for j in range(n):
                x=940+(j%5)*176 if n==20 else 915+j*305
                y=390+j//5*113 if n==20 else 447
                box(x,y,150 if n==20 else 275,93 if n==20 else 257,accent)
                label(x+46,y+(26 if n==20 else 64),f'{j+1:02}',46 if n==20 else 93,mono,bg)
                if n==3:
                    label(x+46,y+175,'PRESENT',34,mono,ink)
                stage(1+j*(.27 if n==20 else 1.1))
        else:
            java=i==8
            rows=json.loads(next(Path('../results').glob(('solen-java' if java else 'docker-baseline')+'/*/samples.json')).read_text())
            a,b=('first_gradle_ms','repeat_gradle_ms') if java else ('first_ms','warm_ms')
            pairs=[(r['measurements'][a],r['measurements'][b]) for r in rows[:20]]
            assert len(pairs)==20 and all(x>y for x,y in pairs)
            label(108,410,'MEDIAN SAVING' if java else 'MEDIAN BUILD TIME',34,mono,accent)
            label(103,505,'253 ms' if java else '79 to 38 ms',104,serif)
            label(108,698,'Median JAR saving   0.29 ms' if java else '20 pairs across 20 sessions',41)
            label(1020,376,'FIRST',30,mono,accent)
            label(1570,376,'REPEAT',30,mono,accent)
            low=min(y for x,y in pairs)
            high=max(x for x,y in pairs)
            def ypos(v): return 800-int(335*(v-low)/(high-low))
            stage(.65)
            for j,(x,y) in enumerate(pairs):
                line(1070,ypos(x),1620,ypos(y),accent,3)
                for xx,v in [(1070,x),(1620,y)]:
                    d.ellipse((xx-7,ypos(v)-7,xx+7,ypos(v)+7),fg)
                stage(1+j*.21)
    line(104,896,1816,896,fg,2)
    label(105,946,notes[i-1],43,serif,accent)
    stage(lengths[i-1]/fps*.63)
    im.resize((480,270)).save(w/f'{i}.png')
    return layers
preview='preview' in sys.argv
if not preview:
    proc=sp.Popen('ffmpeg -y -loglevel error -f rawvideo -pix_fmt rgb24 -s 1920x1080 -r 24 -i - -f f32le -ar 44100 -ac 1 -i work/mix.raw -c:v libx264 -preset veryfast -crf 17 -pix_fmt yuv420p -af loudnorm=I=-16:TP=-1.5:LRA=9 -c:a aac -b:a 160k -movflags +faststart Ampoule.mp4'.split(),stdin=sp.PIPE)
sheet=Image.new('RGB',(1440,1350))
for i,(title,_) in enumerate(scenes,1):
    layers=scene(i,title)
    sheet.paste(Image.open(w/f'{i}.png'),((i-1)%3*480,(i-1)//3*270))
    if preview:
        continue
    print(i,flush=True)
    prev=layers[0][1]
    for j,(time,frame) in enumerate(layers):
        count=(round(layers[j+1][0]*fps) if j+1<len(layers) else lengths[i-1])-round(time*fps)
        data=frame.tobytes()
        for k in range(count):
            if j and k<min(count,10):
                p=1-(1-(k+1)/min(count,10))**3
                proc.stdin.write(Image.blend(prev,frame,p).tobytes())
            else:
                proc.stdin.write(data)
        prev=frame
sheet.save('Storyboard.jpg',quality=93)
if not preview:
    proc.stdin.close()
    assert proc.wait()==0
