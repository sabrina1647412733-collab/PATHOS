"""Isolated CPU image segmentation worker; caller enforces wall-clock timeout."""
import json,sys,io,csv
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import filters,morphology,measure,segmentation,feature
VERSION='micro-seg-1.1'
def segment(raw,parameters):
    gray=raw.astype(np.float32)
    if gray.ndim==3:gray=gray[...,:3].mean(axis=2)
    if gray.size>4_000_000:raise ValueError('Analysis supports up to 4 million pixels; choose an ROI')
    if not np.isfinite(gray).all():raise ValueError('Nonfinite image pixels')
    span=float(np.ptp(gray))
    gray=(gray-float(gray.min()))/span if span else np.zeros_like(gray)
    if parameters['invert']:gray=1-gray
    smooth=filters.gaussian(gray,sigma=parameters['sigma'])
    method=parameters.get('method') or 'otsu'
    threshold=parameters.get('threshold')
    if method=='sauvola' and threshold is None and span:
        win=min(31,max(7,(min(gray.shape)//4)|1))
        local_t=filters.threshold_sauvola(smooth,window_size=win,k=0.18)
        threshold=float(np.mean(local_t))
        mask=smooth>local_t
    else:
        threshold=float(filters.threshold_otsu(smooth)) if threshold is None and span else (threshold or 0)
        mask=smooth>threshold if span else np.zeros(gray.shape,dtype=bool)
    mask=morphology.remove_small_objects(mask,max_size=parameters['min_area']-1)
    mask=ndi.binary_fill_holes(mask)
    if method=='sobel_watershed' and mask.any():
        distance=ndi.distance_transform_edt(mask)
        coords=feature.peak_local_max(distance,min_distance=parameters['min_distance'],labels=mask,exclude_border=False)
        seeds=np.zeros(mask.shape,bool);seeds[tuple(coords.T)]=True
        elevation=filters.sobel(smooth)
        labels=segmentation.watershed(elevation,measure.label(seeds),mask=mask)
    elif parameters['watershed'] and mask.any():
        distance=ndi.distance_transform_edt(mask)
        coords=feature.peak_local_max(distance,min_distance=parameters['min_distance'],labels=mask,exclude_border=False)
        seeds=np.zeros(mask.shape,bool);seeds[tuple(coords.T)]=True
        labels=segmentation.watershed(-distance,measure.label(seeds),mask=mask)
    else:labels=measure.label(mask)
    regions=[r for r in measure.regionprops(labels) if r.area>=parameters['min_area']]
    cleaned=np.zeros(labels.shape,dtype=np.uint16)
    if len(regions)>65000:raise ValueError('Too many objects')
    objects=[]
    for i,r in enumerate(regions,1):
        cleaned[labels==r.label]=i
        objects.append({'label':i,'area_px2':int(r.area),'centroid_x_px':float(r.centroid[1]),'centroid_y_px':float(r.centroid[0]),'eccentricity':float(r.eccentricity),'perimeter_px':float(r.perimeter)})
    return cleaned,objects,threshold
if __name__=='__main__':
    source,outdir,paramfile=sys.argv[1:];out=Path(outdir);parameters=json.loads(Path(paramfile).read_text())
    image=Image.open(source);image.seek(0);image=np.asarray(image)
    roi=parameters.get('roi')
    if roi:
        x,y,w,h=roi
        if x+w>image.shape[1] or y+h>image.shape[0]:raise ValueError('ROI outside image')
        image=image[y:y+h,x:x+w]
    labels,objects,threshold=segment(image,parameters)
    Image.fromarray(labels).save(out/'labels.png')
    if image.ndim==2:
        a=image.astype(float);a=(a-a.min())/max(float(np.ptp(a)),1);rgb=np.repeat((a*255).astype('uint8')[...,None],3,axis=2)
    else:rgb=np.array(Image.fromarray(image).convert('RGB'))
    edge=segmentation.find_boundaries(labels,mode='outer');rgb[edge]=[117,169,165];Image.fromarray(rgb).save(out/'overlay.png')
    summary={'algorithm_version':VERSION,'count':len(objects),'mean_area_px2':float(np.mean([o['area_px2'] for o in objects])) if objects else None,'total_area_px2':sum(o['area_px2'] for o in objects),'threshold_used':threshold,'objects':objects,'evaluation':None,'area_unit':'px2','roi':roi,'coordinate_frame':'ROI-local pixel coordinates' if roi else 'image pixel coordinates','parameters':parameters,'interpretation':'candidate nuclei/foreground regions, not pathogen detection; no ground truth accuracy'}
    (out/'result.json').write_text(json.dumps(summary,allow_nan=False),encoding='utf-8')
    with (out/'objects.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=['label','area_px2','centroid_x_px','centroid_y_px','eccentricity','perimeter_px']);writer.writeheader();writer.writerows(objects)
