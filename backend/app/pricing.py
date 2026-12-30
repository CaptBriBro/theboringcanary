from dataclasses import dataclass

@dataclass(frozen=True)
class PricingEngine:
    base_units: int
    top_multiplier: int
    minimum_units: int
    @staticmethod
    def occupancy_percent(sold_cells: int) -> int:
        return next((m for limit,m in [(1000,100),(2500,120),(5000,150),(7500,200),(9000,300),(10001,500)] if sold_cells<limit),500)
    def quote(self, y: int, w: int, h: int, sold_cells: int) -> int:
        # Fixed-point linear gradient, exact endpoints, round up once.
        numerator = sum(w*self.base_units*(999+(self.top_multiplier-1)*(999-row)) for row in range(y,y+h))*self.occupancy_percent(sold_cells)
        return max(self.minimum_units,(numerator+99899)//99900)
