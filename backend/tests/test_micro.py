import numpy as np
from app.segment_worker import segment
from app.micro import Parameters
import pytest

def params(**kw):return Parameters(**kw).model_dump()
def test_two_isolated_regions_and_blank():
    image=np.zeros((64,64),np.uint8);image[10:20,10:20]=255;image[40:50,40:50]=255
    labels,objects,threshold=segment(image,params(sigma=0,watershed=False,min_area=20))
    assert len(objects)==2 and sum(o['area_px2'] for o in objects)==200
    assert labels.dtype==np.uint16
    assert segment(np.zeros((16,16)),params())[1]==[]
def test_oversized_input_and_nonfinite_rejected():
    with pytest.raises(ValueError):segment(np.zeros((2001,2000)),params())
    with pytest.raises(ValueError):segment(np.array([[float('nan')]]),params())
def test_parameter_limits_and_foreground_polarity():
    with pytest.raises(ValueError):Parameters(sigma=100)
    with pytest.raises(ValueError):Parameters(roi=[0,0,-1,10])
    image=np.ones((32,32),np.uint8)*255;image[10:20,10:20]=0
    assert len(segment(image,params(sigma=0,invert=True,watershed=False))[1])==1
