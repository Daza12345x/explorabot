<h1 align="center">ExploraBot</h1>

<p align="center">
<b>It enters a place it has never seen, maps it on its own and plans its own patrol route.</b><br>
Autonomous mobile robot with LiDAR, simulated in ROS 2 and Gazebo. · <a href="README.md">Español</a>
</p>

[![ExploraBot drives through a warehouse while its map grows on the right](docs/demo.gif)](https://cdn.jsdelivr.net/gh/Daza12345x/explorabot@main/docs/demo.mp4)

<p align="center"><a href="https://cdn.jsdelivr.net/gh/Daza12345x/explorabot@main/docs/demo.mp4"><b>▶ Watch the full video</b></a></p>

No map is given and nobody drives it. The robot looks for the borders between what it has seen and what it
has not, picks one, and repeats until nothing is left to discover. Then it spreads stations over the map,
orders them into a short loop and patrols them.

## Highlights

- **Frontier-based exploration** written from scratch in Python.
- **Nav2** with the Smac 2D planner and the **MPPI** controller (1000 sampled trajectories per cycle).
- **Live SLAM** with a 360° LiDAR and no prior map.
- **Automatic stations and route**: nearest neighbour plus 2-opt.
- **Report after every run**: map, images, data and a video of the map growing.

## Results

One run per world, measured against the simulator's ground truth:

| | Warehouse (14 × 21 m) | Laboratory (10 × 8 m) |
|---|---|---|
| Area explored | 236 m² | 65 m² |
| Exploration time | 3 min 19 s | 2 min 46 s |
| Failed goals | 0 of 28 | 0 of 21 |
| Mean wall error in the map | 3.0 cm | 1.1 cm |
| Mean robot position error | 1.6 cm | 1.6 cm |
| Stations visited | 7 of 7 | 7 of 7 |
| Closest distance to an obstacle | 12 cm | 7 cm |

## Patrol

Each station turns green once the robot has visited it:

![The robot patrols the warehouse while stations turn green on the map](docs/patrulla.gif)

## Try it

You need Ubuntu 22.04 with [ROS 2 Humble](https://docs.ros.org/en/humble/Installation.html).

```bash
git clone https://github.com/Daza12345x/explorabot.git
cd explorabot
rosdep install --from-paths . --ignore-src -y --rosdistro humble    # first time only
./carrito.sh explorar
```

`./carrito.sh explorar laboratorio` runs the smaller world, and `./carrito.sh patrullar` patrols the last saved
map. Code comments and the full documentation are in [Spanish](README.md).

Simulation only: it has not been tested on a physical robot, nor with moving people or objects.

## Credits

Based on Josh Newans' [`my_bot`](https://github.com/joshnewans/my_bot) template. Warehouse models from AWS RoboMaker
and [bcr_bot](https://github.com/blackcoffeerobotics/bcr_bot). Built with help from
[Claude Code](https://claude.com/claude-code). [Apache 2.0](LICENSE.md) license.
