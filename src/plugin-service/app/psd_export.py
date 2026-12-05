import io,re,hashlib
from PIL import Image
from psd_tools import PSDImage
from psd_tools.constants import Tag,Resource
from psd_tools.psd.image_resources import ImageResource
from psd_tools.psd.vector import Path,ClosedPath,ClosedKnotUnlinked,PathFillRule,InitialFillRule
from app.engine import contours

# psd-tools 1.27.0 only defines Resource.PATH_INFO_0..9 and 990..997.
# Never allocate a slot outside this enum set (Resource(2010) raises ValueError).
PATH_SLOTS=tuple(range(2000,2010))+tuple(range(2990,2998))
_PATH_NAME_RE=re.compile(r'^Cut (\d{3}) \| ([A-Za-z0-9._-]+) \| layer (\d+)$')
# Blank carrier layers written by annotate_psd carry this suffix; psd_import
# reads the same constant to recognise them when an export is re-imported.
CARRIER_SUFFIX=' · 路径'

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


_CARRIER_INDEX_RE=re.compile(r'^(?P<base>.*) · L(?P<index>\d+)$')


def _carrier_name(name,index):
    """Carrier layer name: '<piece> · L<source index> · 路径'.

    The source index travels in the name, so a re-import can locate the source
    layer even when every path-resource slot is already taken.
    """
    base=str(name or '裁片')
    tag=' · L%d'%int(index)
    return base[:255-len(tag)-len(CARRIER_SUFFIX)]+tag+CARRIER_SUFFIX


def parse_carrier_name(name):
    """Return (piece name, source layer index or None) for a carrier layer name.

    Returns None when the name does not end with the carrier suffix. Names
    written before the index tag was added yield a None index.
    """
    text=str(name or '')
    if not text.endswith(CARRIER_SUFFIX):return None
    body=text[:-len(CARRIER_SUFFIX)]
    match=_CARRIER_INDEX_RE.match(body)
    if match:return (match.group('base'),int(match.group('index')))
    return (body,None)


def _carrier_layer(psd,piece_name):
    """Find the carrier layer holding one piece's path, if the document has it."""
    for layer in psd.descendants():
        parsed=parse_carrier_name(getattr(layer,'name',''))
        if parsed and parsed[0]==piece_name and layer.has_vector_mask():return layer
    return None


def _drop_previous_export(psd):
    """Remove the path resources written by an earlier export of this document.

    Carrier layers are deliberately left in place. Deleting layers risks
    removing the user's own work, misjudging colour modes and shifting the
    indices that pieces refer to; re-import de-duplicates carriers by piece
    name instead, so repeated exports stay idempotent without touching layers.
    """
    resources=psd._record.image_resources
    stale=[key for key in resources.keys()
           if isinstance(getattr(key,'value',key),int)
           and getattr(key,'value',key) in PATH_SLOTS
           and _parse_path_resource_name(resources[key].name) is not None]
    for key in stale:del resources[key]


def _carrier_bounds(paths,work_size,doc_size,pad=1):
    """Document-pixel bounds covering every path anchor and handle.

    Path points live in work-size coordinates while layer geometry is in
    document pixels, so the box is scaled by the document/work ratio. Keeping
    the carrier inside the path box avoids allocating a full-canvas blank layer
    on 12k production documents.
    """
    import math
    w,h=work_size;dw,dh=doc_size
    xs=[];ys=[]
    for points in paths or []:
        for node in points:
            for i in range(0,len(node)-1,2):
                xs.append(node[i]);ys.append(node[i+1])
    if not xs or not ys or w<=0 or h<=0:return (0,0,dw,dh)
    sx,sy=dw/w,dh/h
    left=max(0,int(math.floor(min(xs)*sx))-pad)
    top=max(0,int(math.floor(min(ys)*sy))-pad)
    right=min(dw,int(math.ceil(max(xs)*sx))+pad)
    bottom=min(dh,int(math.ceil(max(ys)*sy))+pad)
    if right-left<1 or bottom-top<1:return (0,0,dw,dh)
    return (left,top,right,bottom)


def _add_path_carrier(psd,curves,name,bounds,parent=None):
    """Add a blank carrier layer whose vector mask holds one piece path.

    The carrier is fully transparent, so no source raster is clipped or hidden,
    and Photoshop shows the path as a pen-editable layer vector mask, which
    document-level path resources alone do not provide. The channel count
    follows the document colour mode: ``create_pixel_layer`` drops alpha on an
    RGB document, and a fixed 4-channel array is read as CMYK colour planes
    (opaque white) or rejected outright on grayscale.
    """
    import numpy as np
    from psd_tools.api.numpy_io import get_color_channels
    left,top,right,bottom=bounds
    planes=get_color_channels(psd)
    blank=np.zeros((bottom-top,right-left,planes+1),np.uint8)
    target=parent if parent is not None else psd
    layer=target.create_pixel_layer_from_array(blank,name=name,top=top,left=left)
    _set_vector_mask(layer,curves)
    return layer


def _ascii_slug(name,limit=80):
    """ASCII/MacRoman-safe, collision-resistant transliteration of a piece name.

    Chinese names collapse to the same underscores when filtered alone, so a
    deterministic digest of the original UTF-8 name is appended.
    """
    raw=str(name or 'piece')
    slug=re.sub(r'[^A-Za-z0-9._-]','_',raw)
    digest=hashlib.sha256(raw.encode('utf-8')).hexdigest()[:10]
    stem=(slug[:limit-11] or 'piece')
    return '%s-%s'%(stem,digest)


def _path_resource_name(ordinal,piece_name,index):
    """Resource name carries piece identity: Cut NNN | slug | layer INDEX."""
    return 'Cut %03d | %s | layer %d'%(ordinal,_ascii_slug(piece_name),index)


def _parse_path_resource_name(name):
    match=_PATH_NAME_RE.match(str(name or ''))
    return (match.group(2),int(match.group(3))) if match else None


def parse_path_resource(name):
    """Return (ordinal, slug, source layer index) for an exported path resource.

    The ordinal orders same-named pieces, so importers can pair each carrier
    with the resource written for it instead of collapsing onto the first one.
    """
    match=_PATH_NAME_RE.match(str(name or ''))
    return (int(match.group(1)),match.group(2),int(match.group(3))) if match else None


def _set_path_resource(psd,curves,piece_name,index,ordinal):
    """Write a document-level Photoshop path; it never clips a layer raster.

    Returns False when every legal slot is taken. The carrier layer still holds
    the path, so a large piece count degrades instead of failing the export.
    """
    resources=psd._record.image_resources
    used={getattr(k,'value',k) for k in resources.keys()}
    slot=next((s for s in PATH_SLOTS if s not in used),None)
    if slot is None:return False
    blob=Path(items=[PathFillRule(),InitialFillRule(0),*curves]).tobytes(padding=1)
    resources[slot]=ImageResource(key=Resource(slot),
                                  name=_path_resource_name(ordinal,piece_name,index),data=blob)
    return True


def _path_blob_to_paths(blob,size):
    w,h=size;out=[]
    for sub in Path.frombytes(blob):
        if not hasattr(sub,'is_closed'):continue
        nodes=[[k.anchor[1]*w,k.anchor[0]*h,k.preceding[1]*w,k.preceding[0]*h,
                k.leaving[1]*w,k.leaving[0]*h] for k in sub]
        if len(nodes)>=3:out.append(nodes)
    return out


def read_piece_paths(psd,piece_name,source_layer_index=None,layer=None):
    """Read a piece's paths from an exported PSD.

    Document-level path resources written by this module are preferred, matched
    by piece-name slug and source layer index; resources with any other naming
    are ignored. A layer vector mask is the fallback, so legacy exports,
    build_psd products and slot-exhausted exports stay readable.
    """
    wanted_slug=_ascii_slug(piece_name) if piece_name is not None else None
    named=[];indexed=[]
    for key in psd._record.image_resources.keys():
        value=getattr(key,'value',key)
        if not isinstance(value,int) or value not in PATH_SLOTS:continue
        item=psd._record.image_resources[key]
        mapping=_parse_path_resource_name(item.name)
        if mapping is None:continue
        slug,index=mapping
        name_ok=wanted_slug is not None and slug==wanted_slug
        index_ok=source_layer_index is not None and index==source_layer_index
        if not (name_ok or index_ok):continue
        paths=_path_blob_to_paths(item.data,psd.size)
        if not paths:continue
        # A piece name identifies the path; the layer index only disambiguates
        # same-named pieces, so it must never outrank a name match.
        if name_ok:named.append((0 if index_ok else 1,value,paths))
        else:indexed.append((value,paths))
    if named:
        named.sort(key=lambda row:(row[0],row[1]))
        return named[0][2]
    # A name miss must never return another piece's path: an index hit is only
    # trusted when it is unambiguous, otherwise the layer masks are consulted.
    if len(indexed)==1:return indexed[0][1]
    if layer is None:
        layer=next((l for l in psd.descendants() if l.name==piece_name),None)
    if layer is None or not layer.has_vector_mask():
        carrier=_carrier_layer(psd,piece_name)
        if carrier is not None:layer=carrier
    if layer is None:return []
    from app.reference import layer_paths
    return layer_paths(layer,psd.size)


def annotate_psd(source_path,pieces,work_size,allowed_indices):
    """Add independent path objects to a copy of the original document.

    Each piece path is written twice, and neither copy clips a source raster:
    a document-level path resource (machine-readable, carries piece name and
    source layer index) and a blank carrier layer whose vector mask Photoshop
    shows as a pen-editable path. Source pixels and hierarchy stay untouched.
    """
    if not pieces:raise ValueError('没有可导出的裁片')
    w,h=work_size
    if w<=0 or h<=0:raise ValueError('工作尺寸无效')
    from collections import OrderedDict
    from app.psd_import import open_psd
    psd=open_psd(source_path);layers=list(psd.descendants())
    # Piece indices refer to the document as uploaded, so the source layers are
    # captured before the previous export's carriers and resources are removed.
    _drop_previous_export(psd)
    # The index tag must address the source layer in the *exported* document,
    # which can differ once earlier carriers have been removed.
    exported={id(l):i for i,l in enumerate(psd.descendants())}
    by_index=OrderedDict()
    for piece in pieces:
        index=piece.get('sourceLayerIndex')
        if type(index) is not int or index not in allowed_indices or index<0 or index>=len(layers):
            raise ValueError('裁片缺少有效源图层；请重新上传 PSD，不能静默导出缩小版本')
        by_index.setdefault(index,[]).append(piece)
    seen=set();visibility_changed=False;written=0
    for index,group_pieces in by_index.items():
        seen.add(index)
        layer=layers[index]
        target=exported.get(id(layer))
        if target is None:
            raise ValueError('源图层在清理上一轮导出后不可用，请重新上传原始 PSD')
        if len(group_pieces)==1:
            piece=group_pieces[0]
            written+=1
            name=piece.get('name') or layer.name
            points=piece.get('paths',[])
            curves=_paths_to_curves(points,w,h)
            _set_path_resource(psd,curves,name,target,written)
            _add_path_carrier(psd,curves,_carrier_name(name,target),
                              _carrier_bounds(points,(w,h),psd.size))
            if piece.get('name') and piece['name']!=layer.name:layer.name=str(piece['name'])[:255]
            continue
        # Merged layout: keep nest pixels (matches finished files); carriers hold the paths.
        parent=psd.create_group(name='裁片路径')
        for piece in group_pieces:
            name=str(piece.get('name') or '裁片')
            written+=1
            points=piece.get('paths',[])
            curves=_paths_to_curves(points,w,h)
            _set_path_resource(psd,curves,name,target,written)
            _add_path_carrier(psd,curves,_carrier_name(name,target),
                              _carrier_bounds(points,(w,h),psd.size),parent=parent)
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
