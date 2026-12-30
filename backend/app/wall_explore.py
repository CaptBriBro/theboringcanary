"""Read-only wall discovery. A suggestion is neither a quote lock nor a reservation."""
import time
from sqlalchemy import select, func
from .models import Order, Cell, Policy
from .pricing import PricingEngine

SIZES=(100,50,20,10)

def occupied_prefix(rectangles):
    # Difference grid, then summed-area table; all coordinates are 10-pixel cells.
    d=[[0]*101 for _ in range(101)]
    for x,y,w,h in rectangles:
        a,b,c,e=x//10,y//10,(x+w)//10,(y+h)//10
        d[b][a]+=1; d[b][c]-=1; d[e][a]-=1; d[e][c]+=1
    p=[[0]*101 for _ in range(101)]
    for y in range(100):
        for x in range(100):
            d[y][x]+=(d[y-1][x] if y else 0)+(d[y][x-1] if x else 0)-(d[y-1][x-1] if x and y else 0)
            p[y+1][x+1]=int(d[y][x]>0)+p[y][x+1]+p[y+1][x]-p[y][x]
    return p

def suggest(rectangles, pricing, sold_cells, budget_units):
    p=occupied_prefix(rectangles); results=[]
    # One cheapest free square for each preset. Ties prefer bottom, then left.
    for size in SIZES:
        n=size//10
        for y in range(100-n,-1,-1):
            amount=pricing.quote(y*10,size,size,sold_cells)
            if amount>budget_units: break # prices are monotonic in y
            found=False
            for x in range(101-n):
                if p[y+n][x+n]-p[y][x+n]-p[y+n][x]+p[y][x]==0:
                    results.append(dict(x=x*10,y=y*10,w=size,h=size,amount=amount)); found=True; break
            if found: break
    return results

class WallDiscovery:
    def __init__(self, session): self.s=session
    def budget(self, units):
        now=int(time.time()); policy=self.s.get(Policy,1)
        rectangles=self.s.execute(select(Order.x,Order.y,Order.w,Order.h).where((Order.status=='paid')|((Order.status=='reserved')&(Order.expires>now)))).all()
        sold=self.s.scalar(select(func.count()).select_from(Cell).join(Order,Order.id==Cell.order_id).where(Order.status=='paid'))
        pricing=PricingEngine(policy.base_units,policy.top_multiplier,policy.minimum_units)
        return {'as_of':now,'budget_units':units,'items':suggest(rectangles,pricing,sold,units)}
