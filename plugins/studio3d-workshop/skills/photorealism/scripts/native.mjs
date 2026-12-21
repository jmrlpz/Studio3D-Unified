// Optional bindings. No engine import, service, dependencies or render loop ownership.
export function bind(engine, {camera,material,object,light,draw=()=>{}}) {
  const pc=engine==='playcanvas', bab=engine==='babylon'
  if (!pc && !bab && engine!=='three') throw Error("unknown adapter")
  const angle=bab ? Math.PI/180 : 1
  const slots={}
  function property(key,obj,prop,min,max,read=x=>x,write=x=>x) {
    if (!obj || !(prop in obj)) return
    slots[key]={min,max,get:()=>read(obj[prop]),set:v=>{obj[prop]=write(v)}}
  }
  property('verticalDegrees',camera,'fov',1,175,x=>x/angle,x=>x*angle)
  if ((pc && camera?.horizontalFov)||(bab && camera?.fovMode===1)) {
    slots.horizontalDegrees=slots.verticalDegrees
    delete slots.verticalDegrees
  }
  if(pc) property('roughness',material,'gloss',0,1,x=>1-x,x=>1-x)
  else property('roughness',material,'roughness',0,1)
  property('metalness',material,pc?'metalness':bab?'metallic':'metalness',0,1)
  property('intensity',light,'intensity',0,1e7)
  if(pc && object) {
    slots.height={min:-1e5,max:1e5,get:()=>object.getLocalPosition().y,set:y=>{
      const p=object.getLocalPosition()
      object.setLocalPosition(p.x,y,p.z)
    }}
  } else property('height',object?.position,'y',-1e5,1e5)
  const snapshot=()=>Object.fromEntries(Object.entries(slots).map(([k,p])=>[k,p.get()]))
  function apply(settings) {
    const before=snapshot()
    for(const [key,v] of Object.entries(settings)) {
      const spec=Object.hasOwn(slots,key)?slots[key]:null
      if(!spec || !Number.isFinite(v) || v<spec.min || v>spec.max) throw RangeError(key)
    }
    function update(values) {
      for(const [key,v] of Object.entries(values)) slots[key].set(v)
      if(pc) material?.update()
      if(engine==='three') camera?.updateProjectionMatrix()
      draw()
    }
    try {update(settings)} catch(e) {update(before);throw e}
    return snapshot()
  }
  function mount(element) {
    for (const [name,s] of Object.entries(slots)) {
      const label=document.createElement('label'), input=document.createElement('input')
      label.textContent=name
      input.type='number'
      input.min=s.min
      input.max=s.max
      input.step='any'
      input.value=s.get()
      input.addEventListener('change',()=>{if(input.checkValidity()) apply({[name]:input.valueAsNumber})})
      label.append(input)
      element.append(label)
    }
  }
  return {snapshot,apply,mount}
}

// Pass a Playwright page under caller control. Readiness must follow shader compilation.
export async function capture(page,path,timeout=15000) {
  await page.waitForFunction(()=>globalThis.pdevReady===true,null,{timeout})
  await page.screenshot({path,animations:'disabled',timeout})
}
