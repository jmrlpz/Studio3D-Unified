"""Sealed evaluator. Only packets cross the local model boundary."""
import random,statistics
from .worker import Worker
from .base import *
from .skills import route

def tasks(seed):
    r=random.Random(seed)
    depth=r.randint(6,11)
    focal=r.randrange(800,1200,40)
    shift=r.choice([-1,1])*r.randint(15,40)
    yaw=r.choice([30,45,60])
    start=.2
    mirror=r.choice([-1,1])
    offset=r.randint(13,43)*r.choice([-1,1])
    gain=r.choice([.62,.73,.82])
    pix=r.randrange(96,150)
    hz=r.choice([24,25,48])
    length=r.choice([5,7,9])
    delay=r.randrange(10,22)
    h=r.choice([2.91,3.77,5.65])
    pause=r.randint(6,19)
    speed=r.choice([.07,.09,.11])
    goal=r.choice([3.2,4.2,5.2])
    N=hz*length
    return [
     ('identity','A carved fox faces the medallion centre. Choose a local horizontal translation in metres and the sign of the nose in local X. The fox is screen right. The parent scale sign applies to both nose and displacement. Translation changes depth.',
      dict(x_m=start,depth_m=depth,focal_px=focal,yaw_deg=yaw,parent_sign=mirror,desired_pixel_shift=shift,
           projection='u=f*x/depth. For dx=parent_sign*local_delta, x increases by cos(yaw)*dx and depth increases by sin(yaw)*dx.'),
      dict(local_delta_m='number',nose_sign='-1 or 1'),
      'Freeze the target screen u before changing depth. Solve the rational projection by cross multiplication. Screen right is positive.',
      lambda d:[abs(focal*(start+mirror*d['local_delta_m']*math.cos(math.radians(yaw)))/
        (depth+mirror*d['local_delta_m']*math.sin(math.radians(yaw)))-focal*start/depth-shift)<=.8,
        d['nose_sign']*mirror==-1,abs(d['local_delta_m'])<2]),
     ('environment','Translate a dock along local up in metres. Its parent has uniform scale. The two deck lips are offset around the design plane. Match both lips.',
      dict(top_mm=1300+offset,lip_a_mm=1299.4,lip_b_mm=1300.6,local_to_world_scale=1.6,side_view_deg=37),
      dict(dz_m='number'),
      'Compute the midpoint of the two protected heights. Divide the signed world displacement by 1000 and parent scale.',
      lambda d:[abs(1300+offset+1600*d['dz_m']-lip)<=1 for lip in (1299.4,1300.6)]),
     ('material','A wet bronze plaque uses glTF ORM. Set the roughness channel name and a linear multiplier. Match the target without affecting metalness.',
      dict(rgb8=[249,pix,229],roughness_target=round(gain*pix/255,4),light_deg=76),
      dict(channel='R, G or B',factor='number'),
      'Linear channel byte / 255 times material factor gives the measured roughness. Do not apply gamma.',
      lambda d:[d['channel']=='G',0<=d['factor']<=1,abs(pix/255*d['factor']-round(gain*pix/255,4))<=.003]),
     ('dynamics','A copper ball drops from rest onto a plinth. Move the release centre vertically in metres so the bottom contacts on cue. Preserve gravity and radius. No drag.',
      dict(centre_m=h,floor_m=.38,radius_m=.17,g_m_s2=9.81,cue_tick=97,rate=120),
      dict(centre_delta_m='number'),
      'Measure clearance from the bottom. Target clearance is half gravity times squared elapsed seconds. Subtract current clearance.',
      lambda d:[abs(math.sqrt(2*(h+d['centre_delta_m']-.17-.38)/9.81)*120-97)<=1]),
     ('interaction','A player walks past a narrow wall switch. Choose a wall clock tick for E after the pause. Tick 0 is spawn. A tick applies movement before interaction.',
      dict(spawn_m=0,speed_m_per_tick=speed,switch_m=goal,radius_m=.061,pause_start_tick=12,paused_ticks=pause),
      dict(press_tick='integer'),
      'Convert metres to simulated ticks. Add paused ticks exactly once and round to the nearest reachable point.',
      lambda d:[type(d['press_tick']) is int,d['press_tick']>=12+pause,abs(speed*(d['press_tick']-pause)-goal)<=.061]),
     ('temporal','A lenticular mobile completes one positive turn per loop. Export integer frames from zero. Schedule a delayed event in audio samples so the audible onset is at frame 37.',
      dict(fps=hz,length_s=length,device_latency_ms=delay,audio_hz=48000),
      dict(last_frame='integer',radians_per_frame='number',schedule_sample='integer'),
      'Use the sample count as the angular denominator. Subtract device latency in seconds before multiplying by audio rate.',
      lambda d:[type(d['last_frame']) is int and d['last_frame']==N-1,
        abs(d['radians_per_frame']*N-2*math.pi)<.001,type(d['schedule_sample']) is int and
        abs((d['schedule_sample']/48000+delay/1000)*hz-37)<=1])
    ]

def score(description,answer):
    try:
        d=parse(answer)
        if set(d)!=set(description[3]):return False,'wrong fields'
        for key,t in description[3].items():
            if t=='R, G or B':
                if d[key] not in ['R','G','B']:return False,'invalid channel'
            elif type(d[key]) not in (int,float) or abs(d[key])>10**6:return False,'invalid number'
        checks=description[-1](d)
        return all(checks),[i+1 for i,v in enumerate(checks) if not v]
    except (ArithmeticError,ValueError,KeyError,TypeError):return False,'invalid reply'

def instruments(x):
    """Compute reusable measurements from public input only. No scoring oracle."""
    values={}
    if 'focal_px' in x:
        angle=math.radians(x['yaw_deg'])
        values.update(u_now=x['x_m']*x['focal_px']/x['depth_m'],cos=math.cos(angle),sin=math.sin(angle))
    if 'lip_a_mm' in x:
        values.update(measured_world_gap_m=(x['top_mm']-(x['lip_a_mm']+x['lip_b_mm'])/2)/1000)
    if 'rgb8' in x:values.update(linear_orm=[v/255 for v in x['rgb8']])
    if 'cue_tick' in x:values.update(current_clearance=x['centre_m']-x['floor_m']-x['radius_m'],
        predicted_fall_distance=x['g_m_s2']*.5*(x['cue_tick']/x['rate'])**2)
    if 'switch_m' in x:values.update(continuous_sim_tick=(x['switch_m']-x['spawn_m'])/x['speed_m_per_tick'])
    if 'audio_hz' in x:values.update(samples_per_frame=x['audio_hz']/x['fps'],
        latency_samples=x['audio_hz']*x['device_latency_ms']/1000,cycle_length=x['length_s']*x['fps'])
    return {k:round(v,7) if isinstance(v,float) else v for k,v in values.items()}

def pilot(a,out):
    from .contracts import obj,enum
    from .calculations import calculate,catalog
    rubric=read(ROOT/'benchmarks/rubric.json')
    data=tasks(a.seed)
    require(not a.bind or a.calculators,'--bind requires --calculators')
    w=Worker(a.endpoint,a.model,timeout=rubric['seconds_per_call']) if a.arm=='local' else None
    rows=[]
    blind={}
    rng=random.Random(a.seed+3)
    for task in data:
        name,brief,values,form,hint,_=task
        case=dict(brief=brief,input=values,return_fields=form,gate=rubric['criteria'][name])
        arms=['A','B'];rng.shuffle(arms)
        answers={}
        for arm in arms:
            packet=dict(**case)
            if arm=='B':
                packet.update(procedure=hint,skills=route({'environment':'landing','temporal':'loop','dynamics':'impact',
                  'material':'roughness','interaction':'gameplay','identity':'gaze'}[name],limit=1))
            if arm=='B':packet.update(measurements=instruments(values))
            prompt=brief+'\n'+packet['gate']+'\n'
            prompt+='\n'.join(k+' = '+str(v) for k,v in values.items())
            if arm=='B':prompt+='\n'+hint+'\n'+str(packet['skills'])+'\nMeasurements '+str(packet['measurements'])
            prompt+='\nReturn ONLY one JSON object with these fields and types '+encode(form)
            shape=obj(**{k:enum('R','G','B') if v=='R, G or B' else enum(-1,1) if v=='-1 or 1' else dict(type=v)
                         for k,v in form.items()})
            use_calc=arm=='B' and a.calculators
            if use_calc:
                prompt=brief+'\n'+packet['gate']+'\n'+'\n'.join(k+' = '+str(v) for k,v in values.items())
                prompt+='\n'+hint+'\nChoose ONE calculation. Copy the actual input numbers into args in the exact order given. Use 0,1,2 for R,G,B. Screen right is +1, left is -1. Do not supply computed results.\n'
                prompt+='\n'.join(op+'('+', '.join(fields)+')' for op,fields in catalog().items())
                prompt+='\nReturn only operation and args as a JSON object.'
                shape=obj(operation=enum(*catalog()),args=dict(type='array',minItems=4,maxItems=7,items=dict(type='number')))
                if a.bind:
                    measured={k:v for k,v in values.items() if type(v) in (float,int)}
                    if 'rgb8' in values:measured.update(zip(('r','g','b'),values['rgb8']))
                    for raw,field in [('desired_pixel_shift','shift_px'),('roughness_target','target')]:
                        if raw in values:measured[field]=values[raw]
                    # Always require the worker to choose a method and any creative / semantic input.
                    unknown={'channel_index':'For linear maps use R=0 G=1 B=2. ORM stores occlusion, roughness and metallic in that order.',
                        'facing_screen_sign':'Desired gaze in screen axes. Inward on screen right means left (-1), inward on screen left means right (+1).',
                        'frame':'Choose the visible event frame specified in the brief.'}
                    prompt=brief+'\n'+packet['gate']+'\n'+hint+'\nLocked measurements '+encode(measured)
                    prompt+='\nChoose ONE tool matching the required operation. Inputs are bound automatically by name. Supply ONLY the choice value as a number, 0 when no choice is needed.\n'
                    for op,fields in catalog().items():
                        extras=[f for f in fields if f in unknown]
                        prompt+=op+'('+', '.join(fields)+') '+('choice = '+unknown[extras[0]] if extras else 'choice = 0')+'\n'
                    prompt+='Return a JSON object with operation and choice only.'
                    shape=obj(operation=enum(*catalog()),choice=dict(type='integer'))
            if a.arm=='files':
                write(out/'workers'/arm/(name+'.json'),dict(prompt=prompt,schema=shape,seed=a.seed,max_tokens=rubric['max_tokens']))
                continue
            tries=[]
            for i in range(rubric['attempts_extended']):
                start=time.monotonic()
                if w:
                    tokens=w.tokens
                    ans=w.ask(prompt,seed=a.seed+i,max_tokens=rubric['max_tokens'],schema=shape)
                    used=w.tokens-tokens
                else:
                    require(a.answers,'Pass --answers with independent A and B folders')
                    file=path(a.answers,arm+'/'+name+'-'+str(i+1)+'.json')
                    batch=path(a.answers,arm+'/ANSWERS.json')
                    if batch.exists():
                        if i:break
                        ans=encode(read(batch)[name])
                    elif not file.exists() and i:break
                    else:ans=file.read_text(encoding='utf8')
                    used=None
                call=ans
                if use_calc:
                    try:
                        request=parse(call)
                        if a.bind:
                            require(set(request)=={'operation','choice'} and request['operation'] in catalog(),'Invalid tool')
                            fields=catalog()[request['operation']]
                            choices={k:request['choice'] for k in fields if k in unknown}
                            require(choices or request['choice']==0,'Unneeded parameter')
                            request=dict(operation=request['operation'],measurements=measured,choices=choices)
                        ans=encode(calculate(request))
                    except (ValueError,TypeError,ArithmeticError):ans='{}'
                ok,failed=score(task,ans)
                tries.append(dict(passed=ok,failed=failed,answer=ans[:800],call=call[:640] if use_calc else None,tokens=used,seed=a.seed+i,
                    seconds=round(time.monotonic()-start,3) if w else None))
                if ok:break
                prompt+='\nPrevious answer '+call[:400]+' failed. Check all constraints again.'
                if arm=='B':prompt+=' Failed check indices or reason: '+str(failed)+'. '+hint
            answers[arm]=tries
            write(out/'records'/(name+'-'+arm+'.json'),tries)
        if answers:
            blind[name]=[answers[arm][-1]['answer'] for arm in arms]
            rows.append(dict(task=name,order=arms,**answers))
    report=dict(mode=a.arm,seed=a.seed,model=a.model if w else 'external files',rubric_sha256=digest(ROOT/'benchmarks/rubric.json'),
        review='pending',parity='unassessed',human_interventions=0 if w else None,paid_usd=0 if w else None,
        tokens=w.tokens if w else None,format_fallbacks=w.format_fallbacks if w else None,
        protocol='named binding v4' if a.bind else 'typed calculators v3' if a.calculators else 'typed v2',
        scope='structured numeric controls only',rows=rows)
    if rows:
        write(out/'blind.json',blind)
        for effort,i in [('equal',0),('extended',-1)]:
            gains=[int(x['B'][i]['passed'])-int(x['A'][i]['passed']) for x in rows]
            bootstrap=sorted(statistics.mean(rng.choices(gains,k=len(gains))) for _ in range(4000))
            report[effort]=dict(A=sum(x['A'][i]['passed'] for x in rows),B=sum(x['B'][i]['passed'] for x in rows),
                wins=gains.count(1),ties=gains.count(0),losses=gains.count(-1),paired_mean=statistics.mean(gains),
                exploratory_bootstrap_95=[bootstrap[99],bootstrap[3899]])
        if not w and any((a.answers/arm/'ANSWERS.json').exists() for arm in ['A','B']):
            report['extended']=None
    write(out/'pilot.json',report)
    return {k:v for k,v in report.items() if k!='rows'}
