"""Run once in Blender's Text Editor to add View 3D > Sidebar > Studio3D. No automatic handlers."""
import json
import bpy

def fields(context):
    scene=context.scene
    o=context.active_object
    if o:
        for prop in ("location","rotation_euler","scale"):
            yield "Placement",o,prop,prop
        if o.type=='MESH' and o.data.shape_keys:
            for shape in o.data.shape_keys.key_blocks[1:]:
                yield "Geometry",shape,"value",shape.name
        mat=o.active_material
        if mat and mat.node_tree:
            for n in mat.node_tree.nodes:
                if n.type in {"BSDF_PRINCIPLED","VOLUME_SCATTER","BUMP"}:
                    for socket in n.inputs:
                        if not socket.is_linked and socket.name in ("Base Color","Roughness","Metallic","IOR","Subsurface Weight","Transmission Weight","Density","Distance","Strength"):
                            yield "Surface",socket,"default_value",n.name+" / "+socket.name
                if n.type=="MAP_RANGE" and n.label=="Microsurface spread":
                    for i in ("To Min","To Max"): yield "Surface",n.inputs[i],"default_value","Roughness "+i
        if o.type=="LIGHT":
            for prop in ("energy","color","size"):
                if hasattr(o.data,prop): yield "Illumination",o.data,prop,prop
        if o.rigid_body:
            for prop in ("mass","friction","restitution"):
                yield "Dynamics",o.rigid_body,prop,prop
    if scene.world and not scene.world.use_nodes:
        yield "Illumination",scene.world,"color","World"
    yield "Dynamics",scene,"gravity","Gravity"
    if scene.world and scene.world.node_tree:
        for n in scene.world.node_tree.nodes:
            if n.type in {"BACKGROUND","VOLUME_SCATTER","VOLUME_ABSORPTION"}:
                for s in n.inputs:
                    if not s.is_linked and s.name in {"Strength","Density","Color","Anisotropy"}:
                        yield "Weather",s,"default_value",n.name+" / "+s.name
    yield "Animation",scene.render,"fps","Frames per second"
    if scene.camera:
        cam=scene.camera.data
        yield "Optics",cam,"lens","Focal length"
        for prop in ("use_dof","focus_distance","aperture_fstop"):
            yield "Optics",cam.dof,prop,prop
    yield "Output",scene.view_settings,"exposure","Exposure"
    yield "Output",scene.view_settings,"gamma","Gamma"
    yield "Output",scene.render,"resolution_percentage","Size %"
    if scene.render.engine=="CYCLES":
        yield "Output",scene.cycles,"samples","Samples"
        yield "Output",scene.cycles,"use_denoising","Denoise"

def value(v):
    return v if type(v) in (float,int,bool,str) else list(v)

def preset(ctx,slot,store):
    scene=ctx.scene
    key="pdev_"+slot
    items=list(fields(ctx))
    ids=[(a+"/"+d+"/"+b.id_data.name) for a,b,c,d in items]
    if store:
        scene[key]=json.dumps(dict(zip(ids,[value(getattr(b,c)) for a,b,c,d in items])))
    else:
        config=json.loads(scene[key])
        if set(config)!=set(ids): raise ValueError("Select the same object and material")
        previous=[value(getattr(b,c)) for a,b,c,d in items]
        try:
            for k,(_,b,c,_) in zip(ids,items): setattr(b,c,config[k])
        except Exception:
            for v,(_,b,c,_) in zip(previous,items): setattr(b,c,v)
            raise

class PDEV_OT_Preset(bpy.types.Operator):
    bl_idname="pdev.preset"
    bl_label="Studio3D scene preset"
    bl_options={"UNDO"}
    slot:bpy.props.StringProperty()
    store:bpy.props.BoolProperty()
    def execute(self,context):
        try: preset(context,self.slot,self.store)
        except (ValueError,KeyError,TypeError) as exc:
            self.report({"ERROR"},str(exc))
            return {"CANCELLED"}
        return {"FINISHED"}

class PDEV_PT_Live(bpy.types.Panel):
    bl_space_type="VIEW_3D"
    bl_region_type="UI"
    bl_category="Studio3D"
    bl_label="Native parameters"
    def draw(self,context):
        row=self.layout.row()
        for slot in "AB":
            for store in (True,False):
                op=row.operator("pdev.preset",text=("Save " if store else "Load ")+slot)
                op.slot=slot
                op.store=store
        last=None
        for group,owner,attr,name in fields(context):
            if last!=group:
                box=self.layout.box()
                box.label(text=group)
                last=group
            box.prop(owner,attr,text=name)

def register():
    for cls in (PDEV_OT_Preset,PDEV_PT_Live): bpy.utils.register_class(cls)

def unregister():
    for cls in (PDEV_PT_Live,PDEV_OT_Preset): bpy.utils.unregister_class(cls)

if __name__=="__main__": register()
