import io
from PIL import Image
from psd_tools import PSDImage
from psd_tools.constants import Tag
from psd_tools.psd.vector import Path,ClosedPath,ClosedKnotUnlinked,PathFillRule,InitialFillRule
from app.engine import contours

def build_psd(image,foreground,pieces):
    h,w=image.shape[:2]
    psd=PSDImage.new('RGB',(w,h),depth=8)
    source=Image.fromarray(image)
    original=psd.create_pixel_layer(source,name='原图',top=0,left=0)
    original.visible=True
    cutout=psd.create_pixel_layer(source,name='去背景图',top=0,left=0)
    cutout.create_mask(Image.fromarray(foreground))
    slices=psd.create_group(name='裁片')
    for piece in pieces:
        group=slices.create_group(name=piece['name'])
        layer=group.create_pixel_layer(source,name=piece['name'],top=0,left=0)
        curves=[]
        for points in piece.get('paths') or contours(piece['mask_array'],1):
            if len(points)<3:continue
            knots=[]
            for node in points:
                x,y=node[:2];ix,iy,ox,oy=node[2:6] if len(node)>=6 else (x,y,x,y)
                knots.append(ClosedKnotUnlinked(preceding=(iy/h,ix/w),anchor=(y/h,x/w),leaving=(oy/h,ox/w)))
            curves.append(ClosedPath(items=knots,operation=0,index=len(curves)))
        if curves:
            layer._record.tagged_blocks.set_data(Tag.VECTOR_MASK_SETTING1,version=3,flags=0,path=Path(items=[PathFillRule(),InitialFillRule(0),*curves]))
        else:layer.create_mask(Image.fromarray(piece['mask_array']))
    for layer in psd.descendants():layer.name=layer.name
    psd.mark_updated()
    result=io.BytesIO();psd.save(result)
    return result.getvalue()



# Full tiled composite on 12k nests allocates multi‑GB float buffers and times out.
PREVIEW_REFRESH_MAX_PIXELS=8_000_000

def refresh_preview_tiled(psd):
    """Compose short strips instead of allocating a full float32 document canvas.

    Large production nests skip compositing and keep the existing merged preview;
    Photoshop regenerates it on open. Vector-only edits do not need a pixel rebuild.
    """
    if psd.width*psd.height>PREVIEW_REFRESH_MAX_PIXELS:
        psd._updated=False
        return
    import copy
    from psd_tools.composite import composite
    from psd_tools.api.numpy_io import encode_image_data,get_color_channels,_transparency_slot
    channels=get_color_channels(psd);transparency=_transparency_slot(psd,channels)
    covered=set(range(channels))
    if transparency>=0:covered.add(transparency)
    if covered!=set(range(psd.channels)):
        # Spot-channel packing stays with the library's full-depth implementation.
        psd.mark_updated();return
    proxy=copy.copy(psd);proxy._record=copy.copy(psd._record);proxy._record.header=copy.copy(psd._record.header)
    planes=[bytearray() for _ in range(psd.channels)]
    rows=max(16,min(256,1000000//max(psd.width,1)))
    for top in range(0,psd.height,rows):
        bottom=min(psd.height,top+rows)
        color,_,alpha=composite(psd,viewport=(0,top,psd.width,bottom),force=True)
        proxy._record.header.height=bottom-top
        for target,part in zip(planes,encode_image_data(proxy,color,alpha)):target.extend(part)
        del color,alpha
    psd._record.image_data.set_data(planes,psd._record.header)
    # The merged preview now matches the edited layers; save must not compose it again.
    psd._updated=False


def _paths_to_curves(paths,w,h):
    import math
    curves=[];count=0
    for points in paths:
        if len(points)<3:raise ValueError('裁片路径至少需要三个锚点')
        knots=[]
        for node in points:
            count+=1
            if count>100000 or len(node) not in (2,6) or any(type(v) not in (int,float) or not math.isfinite(v) for v in node):
                raise ValueError('裁片钢笔路径无效')
            x,y=node[:2];ix,iy,ox,oy=node[2:6] if len(node)==6 else (x,y,x,y)
            knots.append(ClosedKnotUnlinked(preceding=(iy/h,ix/w),anchor=(y/h,x/w),leaving=(oy/h,ox/w)))
        curves.append(ClosedPath(items=knots,operation=0,index=len(curves)))
    if not curves:raise ValueError('裁片缺少钢笔路径，请先保存修边结果')
    return curves

def _set_vector_mask(layer,curves):
    layer._record.tagged_blocks.set_data(Tag.VECTOR_MASK_SETTING1,version=3,flags=0,path=Path(items=[PathFillRule(),InitialFillRule(0),*curves]))

def annotate_psd(source_path,pieces,work_size,allowed_indices):
    """Write vector masks into a copy of the original document, never its pixels.

    One piece per source layer keeps the old in-place vector mask write.
    Several pieces from one merged nest layer become new empty groups with
    vector masks (same shape as finished production PSDs); the nest raster stays visible.
    """
    if not pieces:raise ValueError('没有可导出的裁片')
    w,h=work_size
    if w<=0 or h<=0:raise ValueError('工作尺寸无效')
    from collections import OrderedDict
    from app.psd_import import open_psd
    psd=open_psd(source_path);layers=list(psd.descendants())
    by_index=OrderedDict()
    for piece in pieces:
        index=piece.get('sourceLayerIndex')
        if type(index) is not int or index not in allowed_indices or index<0 or index>=len(layers):
            raise ValueError('裁片缺少有效源图层；请重新上传 PSD，不能静默导出缩小版本')
        by_index.setdefault(index,[]).append(piece)
    seen=set();visibility_changed=False
    for index,group_pieces in by_index.items():
        seen.add(index)
        if len(group_pieces)==1:
            piece=group_pieces[0]
            layer=layers[index]
            _set_vector_mask(layer,_paths_to_curves(piece.get('paths',[]),w,h))
            if piece.get('name') and piece['name']!=layer.name:layer.name=str(piece['name'])[:255]
            continue
        # Merged layout: keep nest pixels (matches finished files); add vector groups only.
        parent=psd.create_group(name='裁片路径')
        for piece in group_pieces:
            name=str(piece.get('name') or '裁片')[:255]
            group=parent.create_group(name=name)
            _set_vector_mask(group,_paths_to_curves(piece.get('paths',[]),w,h))
    # Keep source content and hierarchy; omitted pieces remain recoverable but hidden.
    for index in allowed_indices:
        if index not in seen:
            layers[index]._record.flags.visible=False
            visibility_changed=True
    for layer in psd.descendants():layer.name=layer.name
    if visibility_changed:
        refresh_preview_tiled(psd)
    else:
        # Vector-only writes leave the existing merged preview valid; avoid GB-scale composite.
        psd._updated=False
    result=io.BytesIO();psd.save(result)
    return result.getvalue()
