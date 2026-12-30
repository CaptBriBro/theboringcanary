from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
import pytest
from app.db import Base
from app.models import Policy,Cell

def test_defaults_and_exclusive_cells():
    engine=create_engine('sqlite://')
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(Policy(id=1)); s.add(Cell(x=0,y=0,order_id='one')); s.commit()
        assert s.get(Policy,1).daily==20
        s.add(Cell(x=0,y=0,order_id='two'))
        with pytest.raises(IntegrityError): s.commit()
