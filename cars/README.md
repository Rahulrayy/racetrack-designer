# Extra cars

Cars that don't come with the simulator. The Formula E and Formula 1 cars are loaded from the simulator
checkout itself (`third_party/laptime-simulation/laptimesim/input/vehicles/`).

- `StockLight_01.ini`: a stock car (petrol, rear-wheel drive, 1,321 kg, 265 kW, 7 gears, very little
  downforce). From the suguinoshita/laptime-simulation fork
  (https://github.com/suguinoshita/laptime-simulation), LGPL-3.0, unchanged. Used with `--car STOCK`.
- `sc-cavallo-360.ini`: Speed Dreams' own supercar, the Cavallo 360 (1,360 kg, 313 kW at 8,500 rpm,
  6 gears, rear-wheel drive, road tyres with grip 1.3, light downforce). Converted from its Speed Dreams
  car file by `scripts/convert_sd_car.py`; the car is by the Speed Dreams team (Eric Espie, Bernhard Wymann
  and others), Free Art License. Used with `--car SD360`, so you can design with the car you drive in
  Speed Dreams. Converting estimates a few things Speed Dreams doesn't state the same way: rolling
  resistance (0.015), fuel use, and the power curve's shape (fitted to its torque curve).
