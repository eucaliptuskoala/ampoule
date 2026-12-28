import React from 'react';
import {Composition, registerRoot, useCurrentFrame} from 'remotion';
import pairs from './pairs.json';

const cuts = [0, 25, 55, 84, 119, 161, 195, 238];
const clamp = x => Math.min(1, Math.max(0, x));
const ease = x => .5 - .5 * Math.cos(Math.PI * clamp(x));
const paper = '#F2EDE9', ink = '#302723', rose = '#E5B9B7', wine = '#84464E';
const range = n => Array.from({length:n}, (_,i) => i);

function Film() {
  const time = useCurrentFrame() / 24;
  const scene = cuts.findIndex(x => x > time) - 1;
  const t = time - cuts[scene];
  const dark = [1,2,5].includes(scene) || (scene === 6 && t >= 33);
  const fg = dark ? paper : ink, accent = dark ? rose : wine;
  const show = (start, end = 100) => ease((t-start)/.8) * ease((end-t)/.55);
  const text = (x,y,value,size=36,style='sans',color=fg,anchor='start') =>
    <text x={x} y={y} fill={color} fontSize={size} textAnchor={anchor}
      fontFamily={style==='mono'?'Menlo':style==='sans'?'Helvetica Neue, Arial':'Georgia'}
      fontStyle={style==='italic'?'italic':'normal'} letterSpacing={size>70?-3:style==='mono'?2:0}>{value}</text>;
  const line = (x,y,X,Y,p=1,color=fg,dashed=false) =>
    <line x1={x} y1={y} x2={x+(X-x)*p} y2={y+(Y-y)*p} stroke={color} strokeWidth={2} strokeDasharray={dashed?'9 10':undefined}/>;
  const dot = (x,y,r=8,color=accent) => <circle cx={x} cy={y} r={r} fill={color}/>;
  const title = (a,b) => <>{text(105,330,a,86,'serif')}{text(105,430,b,86,'italic',accent)}</>;
  const label = s => text(110,104,s,24,'mono',accent);
  const cube = (x,y,s=1) => <g transform={`translate(${x} ${y}) scale(${s})`} stroke={accent} strokeWidth={3} fill={accent} fillOpacity=".08">
    <path d="M0 -155 L150 -75 V95 L0 175 L-150 95 V-75 Z M-150 -75 L0 5 L150 -75 M0 5 V175"/>
    <path d="M-150 95 L0 15 L150 95 M0 15 V-155" strokeDasharray="7 9" opacity=".5"/>
    {range(7).map(i=><path key={i} d={`M-126 ${-60+i*21} l105 56`} opacity=".45"/>)}
  </g>;
  const orbit = (x,y,r) => <g transform={`translate(${x} ${y}) rotate(${time*5})`}>
    {range(60).map(i=><g key={i} transform={`rotate(${i*6})`} opacity=".43">{line(0,r,0,r+(i%5?7:22))}</g>)}
    {dot(0,-r,10)}
  </g>;
  return <svg width="1920" height="1080" viewBox="0 0 1600 900" style={{background:dark?ink:paper}}>
    <defs>
      <radialGradient id="mist"><stop stopColor={dark?'#76565A':'#D2B9BA'} stopOpacity=".58"/><stop offset="1" stopColor={dark?ink:paper} stopOpacity="0"/></radialGradient>
      <linearGradient id="glass">{['#8B7571','#FAECE6','#A48F8C','#3B3A37','#C9BEBF','#FFF9EE','#6A564F'].map((c,i)=><stop key={i} offset={['0','5%','16%','47%','83%','92%','100%'][i]} stopColor={c}/>)}</linearGradient>
    </defs>
    <circle cx={1170+90*Math.sin(time/7)} cy="435" r="690" fill="url(#mist)"/>
    <g opacity={Math.min(1,(cuts[scene+1]-time)*2,scene?t*2:1)}>
    {scene===0 && <>
      {label('IVAN BODNAR   /   PERSONAL EXPERIMENT')}
      {text(98,395,'Architect',151,'serif')}
      <g opacity={show(4)}>{text(110,481,'From a prompt to a working project',36,'italic',accent)}</g>
      {orbit(1170,438,291)}
      {['User request','AI agent','Generate code','Run & inspect','Revise'].map((s,i)=>
        <g key={s} opacity={show(5+i*2.7)}>
          {i>0 && line(1020,246+(i-1)*98,1020,246+i*98,1,accent)}
          {dot(1020,246+i*98,10)}{text(1060,257+i*98,s,34)}
        </g>)}
      <g opacity={show(19)}>{line(110,689,710,689,ease((t-19)/2))}{text(110,753,'Where does the code run?',43,'serif')}</g>
    </>}
    {scene===1 && <>
      {label('DOCKER   /   TEMPORARY WORKSPACE')}
      <g opacity={show(0,24)}>{title('One task,','one container.')}</g>
      <g opacity={show(24)}>{title('Who cleans up','after a crash?')}</g>
      {orbit(1170,451,280)}
      <g opacity={1-show(8,12)}>{cube(1170,451+9*Math.sin(t),ease(t/2))}</g>
      <g opacity={show(8,12)}>{text(1170,465,'Removed',48,'italic',rose,'middle')}</g>
      {['Create → Run → Remove','What if memory runs out?','What if the task never ends?','What if the worker disappears?'].map((s,i)=>
        <g key={s} opacity={show([2,13,17,21][i],[13,17,21,26][i])}>{text(110,660,s,37)}</g>)}
    </>}
    {scene===2 && <>
      {label('PERSONAL EXPERIMENT   /   01')}
      {text(93,420,'Ampoule',158,'serif')}
      {orbit(1170,451,327)}
      <g transform={`translate(1170 ${450+10*Math.sin(t/2)}) rotate(${14-14*ease(t/9)})`}>
        <path d="M-38 -276 Q0 -303 38 -276 L29 -127 Q19 -99 61 -70 Q105 -44 105 0 V240 Q105 270 78 270 H-78 Q-105 270 -105 240 V0 Q-105 -44 -61 -70 Q-19 -99 -29 -127 Z" fill="url(#glass)" fillOpacity=".6" stroke={paper} strokeWidth="2"/>
        <path d="M-97 70 Q0 91 97 70 V237 Q97 259 74 259 H-74 Q-97 259 -97 237Z" fill={rose} opacity=".53"/>
        <ellipse cy="70" rx="97" ry="12" fill={rose} opacity=".8"/>
        {line(-32,-144,32,-144,1,rose)}
        <path d="M-74 0 V222 M-20 -257 L-15 -164" stroke="white" opacity=".63" strokeWidth="5" strokeLinecap="round"/>
      </g>
      <g opacity={show(6,20)}>{text(108,515,'A single-use environment',47,'italic',rose)}</g>
      <g opacity={show(20)}>{text(108,515,'Architect  →  Standalone sandbox',36)}</g>
      {['Create','Use','Dispose'].map((s,i)=><g key={s} opacity={show(13+i*2)}>{text(110+i*211,747,s,31,'mono',rose)}</g>)}
    </>}
    {scene===3 && <>
      {label('RESEARCH QUESTION')}
      <g opacity={show(0,9)}>{title('How does isolation','change the outcome?')}
        {text(110,653,'Performance     /     Resource isolation     /     Reliability',39)}</g>
      <g opacity={show(9)}>
        {text(800,209,'Benchmark runner',45,'serif',fg,'middle')}
        {line(800,246,800,342,ease((t-9)/2))}
        {text(800,432,'SandboxManager',80,'serif',accent,'middle')}
        {['Docker','Hardened Docker','Kubernetes Jobs'].map((s,i)=>{
          const x=308+i*492;
          return <g key={s} opacity={show(17+i*3)*(i?1-.55*ease((t-28)/2):1)}>
            <path d={`M800 470 V540 H${x} V638`} stroke={accent} strokeWidth="2" fill="none" strokeDasharray={i?'9 9':undefined}/>
            {dot(x,638)}{text(x,715,s,43,'sans',fg,'middle')}
            {text(x,775,i?'PLANNED':'BASELINE',23,'mono',accent,'middle')}
          </g>})}
      </g>
    </>}
    {scene===4 && <>
      {label(t<34?'DOCKER BASELINE   /   PYTHON':'SECOND WORKLOAD   /   SOLEN')}
      <g opacity={show(0,18)}>
        {text(100,300,t<7?'Measuring the baseline':'Same code, every time.',90,'serif')}
        {text(110,390,t<7?'A single workspace':'Fixed workload   /   No live AI calls',38,'italic',accent)}
        {line(137,610,1427,610,ease(t/6),accent)}
        {['Create','Write','Run','Repeat','Remove'].map((s,i)=><g key={s} opacity={show(i*1.25)}>
          {dot(137+i*322,610,12)}{text(137+i*322,681,s,31,'sans',fg,i===0?'start':i===4?'end':'middle')}
        </g>)}
        {dot(137+1290*((t%6)/6),610,18,ink)}
      </g>
      <g opacity={show(18,34)}>
        {text(100,288,'20 sessions',72,'serif')}
        <g opacity={show(22)}>{text(110,453,'104 ms',96,'italic',accent)}{text(110,516,'Median startup',33)}</g>
        {range(5).map(i=><g key={i} opacity=".53">{line(776,678-i*116,1460,678-i*116)}{text(743,686-i*116,i*25,22,'mono',fg,'end')}</g>)}
        {text(748,163,'ms',24,'mono')}
        {pairs.map(([a,b],i)=>{
          const p=ease((t-19-i*.13)/3);
          return <g key={i} opacity={show(18+i*.13)*.68}>
            {line(847,678-a*4.64,1384,678-b*4.64,p,accent)}
            {dot(847+537*p,678-(a+(b-a)*p)*4.64,5)}
          </g>})}
        {text(847,743,'First run',30,'sans',fg,'middle')}{text(1384,743,'Repeat',30,'sans',fg,'middle')}
        <g opacity={show(26)}>{text(110,667,'79 → 38 ms',65,'serif',accent)}{text(110,723,'Median execution',33)}</g>
      </g>
      <g opacity={show(34)}>
        {title('Java builds','with Gradle')}
        {text(110,640,'20 clean build pairs',38)}
        {range(20).map(i=><g key={i} opacity={show(34+i*.19)}>{dot(900+i%5*116,243+Math.floor(i/5)*103,28)}</g>)}
        {text(1132,711,'20 / 20 faster on repeat',41,'serif',accent,'middle')}
      </g>
    </>}
    {scene===5 && <>
      {label('FAILURE SIMULATION   /   DOCKER')}
      <g opacity={show(0,22)}>
        {line(800,185,800,746,1,'#8B7571')}
        {[0,1].map(i=><g key={i} transform={`translate(${410+780*i} 0)`} opacity={show(i?8:0)}>
          {text(0,238,i?'Worker crash':'Normal exit',57,'serif',fg,'middle')}
          <g opacity={i?1:1-ease(t-5)}>{cube(0,465,.83)}</g>
          <g opacity={show(i?12:5)}>{text(0,706,i?('Check at +'+(2*ease((t-14)/2)).toFixed(1)+' s'):'20 / 20 removed',39,'mono',rose,'middle')}</g>
          {i===1 && <g opacity={show(16)}>{text(0,780,'Container ID found',33,'italic',rose,'middle')}</g>}
        </g>)}
      </g>
      <g opacity={show(22)}>
        {text(91,458,'3 / 3',220,'serif',rose)}
        {text(110,568,'IDs still present at two seconds',41)}
        {range(3).map(i=><g key={i} opacity={show(22+i*.65)*(1-ease(t-29-i*.48))}>{cube(891+i*238,418,.65)}</g>)}
        <g opacity={show(30)}>{text(1150,442,'Removed by observer',47,'italic',rose,'middle')}</g>
        {text(110,765,'Container existence was measured. Process activity was unknown.',29)}
      </g>
    </>}
    {scene===6 && <>
      <g opacity={show(0,12)}>
        {label('REFLECTION')}
        {title('What survives','a failure?')}
        {orbit(1170,440,291)}{cube(1170,440,.95)}
        <g opacity={show(6)}>{text(110,652,'Who owns the last step?',43)}</g>
      </g>
      <g opacity={show(12,33)}>
        {label('NEXT EXPERIMENT   /   PROPOSED')}
        {text(105,256,'Back to Architect',86,'serif')}
        {['Resource limits','Execution deadlines','Independent cleanup'].map((s,i)=><g key={s} opacity={show(12+i*2)}>
          {line(112,350+i*110,741,350+i*110,ease((t-12-i*2)/2),accent)}
          {text(116,420+i*110,s,40)}
        </g>)}
        {cube(1160,450,.81)}
        <g opacity={show(20)}>{orbit(1160,450,235)}{text(800,804,'Recovery time    /    Active sessions    /    Startup cost',37,'italic',accent,'middle')}</g>
      </g>
      <g opacity={show(33)}>
        {text(800,208,'AMPOULE',29,'mono',rose,'middle')}
        {text(800,422,'Cleanup must survive',101,'serif',fg,'middle')}
        <g opacity={show(36)}>{text(800,550,'the coordinator.',103,'italic',rose,'middle')}</g>
        {text(800,759,'Ivan Bodnar    /    Personal Experiment',29,'sans',fg,'middle')}
      </g>
    </>}
    </g>
  </svg>;
}

registerRoot(() => <Composition id="Ampoule" component={Film} width={1920} height={1080}
  fps={24} durationInFrames={cuts.at(-1)*24}/>);
