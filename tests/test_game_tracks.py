"""game_tracks.py: the cells worked out, the CSV files, and what is refused. No cartridge needed."""
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import game_tracks as tracks  # noqa: E402

SECTORS = "ceiling,floor,middle_x,middle_z\n0,10,50,50\n0,10,150,50\n"
# Two squares of 100 side by side, the second on the right of the first; solid but for the side they share.
WALL_HEAD = "sector,x,z,wall_top,wall_bottom,up_scale,floor_u,floor_v,texture,flags,floor,ceiling,length\n"
CORNERS = ((0, 0, 0), (0, 0, 100), (0, 100, 100), (0, 100, 0), (1, 100, 0), (1, 100, 100), (1, 200, 100), (1, 200, 0))
SHARED = (2, 4)
WALLS = WALL_HEAD + "".join(f"{s},{x},{z},-50,0,16384,0,0,27,{'0x100' if k in SHARED else '0x1100'},0,-50,64\n"
                            for k, (s, x, z) in enumerate(CORNERS))


def city():
    return tracks.read_city({"sectors.csv": SECTORS, "walls.csv": WALLS}, "town")


def path_of(*points):
    """(segment, x, z) or (segment, x, z, branch segment, branch step)"""
    rows = [dict(zip(("segment", "x", "z", "branch_segment", "branch_step"), (*p, 0xFFFF, 0xFFFF)[:5])) for p in points]
    tracks.complete_path(rows, tracks.Plan(*city()))
    return rows


class TestTheRecords(unittest.TestCase):
    def test_columns_fill_distinct_bytes(self):
        for kind, columns in tracks.COLUMNS.items():
            used = [b for c in columns for b in range(c.at, c.at + struct.calcsize(c.form))]
            self.assertEqual(len(used), len(set(used)), kind)
            self.assertLess(max(used), tracks.SIZES[kind], kind)

    def test_a_byte_without_a_column_is_refused(self):
        self.assertEqual(tracks.read_records(bytes(24), "path", 0, 1)[0]["x"], 0)
        with self.assertRaisesRegex(ValueError, r"\+0x08 that no column has"):
            tracks.read_records(bytes(8) + b"\1" + bytes(15), "path", 0, 1)
        with self.assertRaisesRegex(ValueError, "cut short"):
            tracks.read_records(bytes(30), "path", 0, 2)


class TestTheCity(unittest.TestCase):
    def test_what_is_worked_out(self):
        sectors, walls = city()
        self.assertEqual([(s["first"], s["count"], s["number"]) for s in sectors], [(0, 4, 0), (4, 4, 1)])
        self.assertEqual([w["across"] for w in walls], [0xFFFF, 0xFFFF, 1, 0xFFFF, 0, 0xFFFF, 0xFFFF, 0xFFFF])
        self.assertEqual([(w["normal_x"], w["normal_z"]) for w in walls[:4]],
                         [(4096, 0), (0, -4096), (-4096, 0), (0, 4096)])
        self.assertEqual((walls[0]["next_top"], walls[0]["unused_up"]), (-50, 256))

    def test_a_file_with_the_old_names_is_read(self):
        head, row = WALL_HEAD.strip(), WALLS.splitlines()[1]
        old = tracks.parse_csv("walls", f"{head},near_top\n{row},-70\n", "walls.csv")
        self.assertEqual(old[0]["next_top"], -70)
        with self.assertRaises(ValueError):
            tracks.parse_csv("walls", f"{head},near_top,next_top\n{row},-70,-70\n", "walls.csv")

    def test_a_length_is_whole(self):
        self.assertEqual(tracks.normal_of(0, 0, 2464, 1120), (1695, -3729))
        self.assertEqual(tracks.normal_of(5, 5, 5, 5), (0, 0))

    def test_places_and_walls(self):
        plan = tracks.Plan(*city())
        self.assertEqual([plan.sector_at(x, 50) for x in (50, 100, 150, 250)], [0, 0, 1, 0xFFFF])
        self.assertEqual(plan.wall_ahead(50, 50, 4096, 0), 150)
        self.assertIsNone(plan.wall_ahead(250, 50, 4096, 0))
        self.assertEqual(plan.line_across(50, 50, 4096, 0), (3, 9))      # the side they share is not solid
        self.assertEqual(plan.line_across(250, 50, 4096, 0), (3, 0))     # nothing ahead

    def test_a_line_and_a_walls_corners(self):
        def across(*wall):
            plan = tracks.Plan([], [])
            plan.solid = [wall]
            return plan.line_across(0, 0, 4096, 0)

        self.assertEqual(across(1600, 0, 1600, 900), (0, 100))           # through its first corner: met
        self.assertEqual(across(1600, 900, 1600, 0), (0, 0))             # through its second: not
        self.assertEqual(across(1600, 3, 1600, 903), (0, 100))           # up to 1/256th before the first
        self.assertEqual(across(1600, 4, 1600, 904), (0, 0))
        self.assertEqual(across(1600, -897, 1600, 3), (0, 100))          # none after the second
        self.assertEqual(across(1600, -900, 1600, 0), (0, 0))
        self.assertEqual(across(15, -5, 15, 5), (0, 0))                  # less than 1/256th away
        self.assertEqual(across(-1600, -5, -1600, 5), (100, 0))
        self.assertEqual(across(0, 0, 1600, 0), (0, 0))                  # along the line

    def test_which_walls_stop_a_line(self):
        sectors, walls = city()
        walls[2]["flags"] |= tracks.WALL                                 # solid, though a sector is across
        self.assertEqual(tracks.Plan(sectors, walls).line_across(50, 50, 4096, 0), (3, 3))
        self.assertEqual(tracks.Plan(sectors, walls).line_across(150, 50, 4096, 0), (3, 3))
        for wall in walls:
            wall["flags"] &= ~tracks.WALL                                # nothing across, but not solid
        self.assertEqual(tracks.Plan(sectors, walls).line_across(50, 50, 4096, 0), (0, 0))

    def test_the_nearest_wall_each_way_in_any_order(self):
        near, far = [(1600 * way, -50, 1600 * way, 50) for way in (1, -1)], [(3200, -50, 3200, 50),
                                                                             (-3200, -50, -3200, 50)]
        for solid in (near + far, far + near):
            plan = tracks.Plan([], [])
            plan.solid = solid
            self.assertEqual(plan.line_across(0, 0, 4096, 0), (100, 100))

    def test_a_divisor_is_cut_downward(self):
        plan = tracks.Plan([], [])
        plan.solid = [(0, -30, 16000, 25)]                               # 55 * 4095 / 256 is 879.8
        self.assertEqual(plan.line_across(0, 0, 4095, 0), (0, 30 * 16000 // 880))
        plan.solid = [(0, 30, 16000, -25)]
        self.assertEqual(plan.line_across(0, 0, 4095, 0), (0, 30 * 16000 // 879))

    def test_walls_out_of_order_are_refused(self):
        lines = WALLS.splitlines(keepends=True)
        with self.assertRaisesRegex(ValueError, "must follow the order"):
            tracks.read_city({"sectors.csv": SECTORS, "walls.csv": "".join(lines[:1] + lines[5:] + lines[1:5])}, "town")
        with self.assertRaisesRegex(ValueError, "each must have some"):
            tracks.read_city({"sectors.csv": SECTORS, "walls.csv": "".join(lines[:5])}, "town")


class TestThePath(unittest.TestCase):
    def test_directions_and_distances(self):
        path = path_of((0, 10, 10), (0, 40, 50), (0, 140, 50))
        self.assertEqual([p["distance"] for p in path], [0, 50, 150])
        self.assertEqual([p["sector"] for p in path], [0, 0, 1])
        self.assertEqual(path[1]["direction"], 0)
        self.assertEqual(tracks.direction_of(0, 5), 4095)
        self.assertEqual(tracks.direction_of(0, -5), 65536 - 4095)

    def test_a_shortcut_takes_the_distances_of_the_lap(self):
        path = path_of((0, 0, 10), (0, 50, 10, 1, 1), (0, 100, 10), (0, 150, 10), (0, 200, 10),
                       (1, 0, 10), (1, 50, 10), (1, 80, 10, 0, 3), (1, 100, 10))
        self.assertEqual([p["distance"] for p in path[5:]], [0, 100, 160, 200])

    def test_a_distance_is_cut_before_it_is_stretched(self):
        path = path_of((0, 0, 10), (0, 50, 10, 1, 1), (0, 150, 10), (0, 1000, 10), (0, 1050, 10),
                       (1, 0, 10), (1, 1, 11), (1, 2, 12), (1, 3, 13, 0, 3), (1, 4, 14))
        # 1.41, 2.83, 4.24 and 5.66 long: 1, 2, 4 and 5 fifths of the 1,050 to go
        self.assertEqual([p["distance"] for p in path[5:]], [0, 210, 420, 840, 1050])

    def test_the_way_by_a_shortcut(self):
        path = path_of((0, 10, 10), (0, 20, 10, 1, 1), (0, 30, 10), (0, 40, 10),
                       (1, 20, 20), (1, 25, 30), (1, 30, 30, 0, 3))
        points, links = tracks.route_of(path)
        self.assertEqual(points, [0, 1, 2, 3, 0, 5, 3])
        self.assertEqual(links, {1: 5, 6: 3, 3: 6})

    def test_wrong_paths_are_refused(self):
        with self.assertRaisesRegex(ValueError, "segment 2 cannot come after"):
            path_of((0, 0, 0), (2, 5, 5))
        with self.assertRaisesRegex(ValueError, "no point 7 in segment 1"):
            tracks.route_of(path_of((0, 0, 0, 1, 7), (1, 5, 5)))


class TestTheGates(unittest.TestCase):
    def test_a_gate_goes_to_the_walls(self):
        path = path_of((0, 50, 50), (0, 150, 50))
        gates = [{} for _ in range(4)]
        tracks.complete_gates(gates, path, tracks.Plan(*city()))
        self.assertEqual([g["point"] for g in gates], [0, 1, 0, 1])
        self.assertEqual((gates[0]["normal_x"], gates[0]["normal_z"]), (4096, 0))
        self.assertEqual((gates[0]["left_z"], gates[0]["right_z"]), (50 + 64, 50 - 64))
        self.assertEqual((gates[0]["left_x"], gates[0]["right_x"]), (50, 50))
        with self.assertRaisesRegex(ValueError, "3 rows, and the path makes 4"):
            tracks.complete_gates(gates[:3], path, tracks.Plan(*city()))

    def test_a_heading_is_the_games_own_sine_brought_to_length(self):
        self.assertEqual([tracks.heading(d) for d in (0, 4095, 8191, 61441)],
                         [(16384, 0), (6, 16384), (-16384, 6), (6, -16384)])
        self.assertEqual(tracks.heading(63489), (11590, -11581))
        self.assertEqual(tracks.heading(4097), (-6, 16384))

    def test_the_cuts_of_a_normal_and_of_a_line(self):
        path, plan = path_of((0, 50, 50), (0, 150, 50)), tracks.Plan(*city())
        found = {}
        for direction in (4095, 4097):
            path[0]["direction"] = direction
            gates = [{} for _ in range(4)]
            tracks.complete_gates(gates, path, plan, True)
            found[direction] = [gates[0][name] for name in ("normal_x", "right_z", "left_z")]
        # 6 quarters give 1 and -6 give -2: the normal is cut downward, and the line apart from it
        self.assertEqual(found, {4095: [1, 50 - 8, 50 + 8], 4097: [-2, 50 + 4, 50 - 4]})

    def test_a_side_without_a_wall_is_refused(self):
        sectors, walls = city()
        walls[1]["flags"] = 0x100
        path = path_of((0, 50, 50), (0, 150, 50))
        with self.assertRaisesRegex(ValueError, r"gates, row 1: no solid wall to the left of \(50, 50\)"):
            tracks.complete_gates([{} for _ in range(4)], path, tracks.Plan(sectors, walls))
        written = dict(zip(tracks.GATE_ENDS, (50, 90, 50, 10)))
        left = {"left_x": 50, "left_z": 90}
        gates = [dict(left), dict(written), dict(written), dict(written)]
        tracks.complete_gates(gates, path, tracks.Plan(sectors, walls))
        self.assertEqual([gates[0][name] for name in ("left_x", "left_z", "right_x")], [50, 90, 50])
        self.assertLess(gates[0]["right_z"], 50)                         # the side that has a wall is worked out
        with self.assertRaisesRegex(ValueError, "no solid wall to the left"):
            tracks.complete_gates([{"left_x": 50}, *gates[1:]], path, tracks.Plan(sectors, walls))

    def test_a_drag_and_a_written_normal(self):
        path, plan = path_of((0, 50, 50), (0, 150, 50)), tracks.Plan(*city())
        gates = [{} for _ in range(4)]
        tracks.complete_gates(gates, path, plan, tracks.is_drag("docks_drag_reversed"))
        self.assertEqual((gates[0]["left_z"], gates[0]["right_z"]), (50 + 16384, 50 - 16384))
        gates = [{"normal_x": 0, "normal_z": 4096}, {"left_x": 7}, {}, {}]
        tracks.complete_gates(gates, path, plan, tracks.is_drag("docks_drift"))
        self.assertEqual([gates[0][name] for name in tracks.GATE_ENDS], [50 - 64, 50, 50 + 13 * 16, 50])
        self.assertEqual((gates[1]["left_x"], gates[1]["left_z"]), (7, 50 - 64))     # the way back

    def test_gates_that_follow_the_rule_are_not_written(self):
        path, plan = path_of((0, 50, 50), (0, 150, 50)), tracks.Plan(*city())
        gates = [{} for _ in range(4)]
        tracks.complete_gates(gates, path, plan)
        self.assertEqual(tracks.bare_gates(gates, path, plan), [{}] * 4)
        gates[1]["left_z"] += 1
        self.assertEqual(tracks.bare_gates(gates, path, plan)[1], {"left_x": 149, "left_z": -13})

    def test_a_place_keeps_the_last_gate_it_had(self):
        gate = {name: 1 for name in ("left_x", "left_z", "right_x", "right_z", "normal_x", "normal_z", "stands_for")}
        every = {name + way: [{**gate, "point": k}] * (3 if k == 0 and not way else 1)
                 for k, name in enumerate(tracks.GAME_ORDER) for way in ("", "_reversed")}
        filled = tracks.filled_gates(every)
        last = filled["docks_drift_reversed"]
        self.assertEqual(len(last), 256)
        self.assertEqual([(g["left_x"] == tracks.END, g["point"]) for g in last[:4]],
                         [(False, 15), (True, 0), (True, 0), (True, 0xCDCD)])


class TestTheFiles(unittest.TestCase):
    def test_empty_cells_come_back(self):
        sectors, walls = city()
        walls[2]["child"] = 5                     # against the rule: written
        files = tracks.city_files(sectors, walls)
        self.assertEqual(tracks.read_city(files, "town"), (sectors, walls))
        rows = files["walls.csv"].splitlines()
        child = rows[0].split(",").index("child")
        self.assertEqual([row.split(",")[child] for row in rows[1:4]], ["", "", "5"])

    def test_placements_in_shares_and_names(self):
        text = ("type,x,z,mesh,picture,status,flags,pair,scale,period,partner\n"
                "TYPE_SCENERY,50.5,20,91,811,0x1005,0x2,255,1200,27,1024\n")
        things = tracks.parse_csv("placements", text, "x")
        tracks.complete_placements(things, tracks.Plan(*city()))
        self.assertEqual((things[0]["type"], things[0]["x"], things[0]["sector"]), (40, 50 * 256 + 128, 0))
        self.assertIn(".type = TYPE_SCENERY, .x = 12928", tracks.include_list("placements", things))
        self.assertIn(".unusedPair = { 255, 255 }", tracks.include_list("placements", things))

    @unittest.skipUnless((tracks.LISTS / tracks.STAMP).is_file(), "the build has not made the lists")
    def test_no_gate_of_the_cartridge_is_written(self):
        """A rule that misses a gate would not break the build: the file would only say more."""
        rows = [row for name, _ in tracks.TRACK_CITIES
                for row in (tracks.LISTS / name / "gates.csv").read_text(encoding="ascii").splitlines()[1:]]
        self.assertEqual(len(rows), 1683)
        self.assertEqual({row.split(",", 2)[2].strip(",") for row in rows}, {""})

    def test_wrong_cells_are_refused(self):
        for text, fault in (("segment,x,z\n0,1\n", "2 cells, not 3"), ("segment,x,z\n0,1,\n", "z is empty"),
                            ("segment,x,z\n0,1,one\n", "z cannot be 'one'"), ("segment,x,y\n0,1,2\n", "'y' is not known"),
                            ("segment,x,x\n0,1,2\n", "there twice"), ("segment,x,z\n", "has no row"), ("", "is empty"),
                            ("segment,x,z,direction\n0,1,2,70000\n", "direction cannot be '70000'")):
            with self.assertRaisesRegex(ValueError, fault):
                tracks.parse_csv("path", text, "path.csv")

    def test_the_sources_have_each_track_in_order(self):
        text = (ROOT / "src" / "data" / "track_lists.c").read_text(encoding="utf-8")
        folders = re.findall(r"#define FOLDER (\w+)\n#define CITY   (\d)", text)
        self.assertEqual([(name, int(number)) for name, number in folders], tracks.TRACK_CITIES)
        self.assertEqual(re.findall(r'#include "(\w+)/gates.inc"', text), [name for name, _ in tracks.TRACK_CITIES])
        self.assertEqual(sorted(tracks.GAME_ORDER), sorted(name for name, _ in tracks.CIRCUITS))
        for k, c in enumerate(tracks.CITIES[:4]):
            self.assertRegex(text, rf"CITY{k}_NODES +{c.sector_count}\n#define CITY{k}_POINTS +{c.wall_count}\n")


if __name__ == "__main__":
    unittest.main()
