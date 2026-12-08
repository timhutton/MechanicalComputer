# things that come with Blender:
import bpy
from functools import reduce
import importlib
from itertools import combinations
import math
import subprocess
import sys

# things that need to be installed into Blender's Python using e.g.
# Run https://github.com/luigipacheco/blenderpipinstaller
# (with Blender 5.3 on Windows I couldn't get any other install method to work)
# and install:
# 1) build123d
# 2) git+https://github.com/GarryBGoode/py_gearworks
# (and need to run Blender in administrator mode)
from build123d import *
from py_gearworks import *


def part_to_blender(part, tolerance):
    """Convert a Build123d Part to a Blender object."""
    raw_verts, triangles = part.tessellate(tolerance=tolerance)
    verts = [(v.X, v.Y, v.Z) for v in raw_verts]
    part_name = part.label or "part"
    mesh_data = bpy.data.meshes.new(part_name + "_mesh")
    mesh_data.from_pydata(verts, [], triangles)
    mesh_data.update()
    obj = bpy.data.objects.new(part_name, mesh_data)
    bpy.context.collection.objects.link(obj)
    new_material = bpy.data.materials.new(part_name + "_material")
    new_material.diffuse_color = (*np.random.random(3) / 2 + 0.5, 1)
    obj.data.materials.append(new_material)
    obj.active_material_index = len(obj.data.materials) - 1
    return obj


def check_proximity(parts, tolerance):
    """Check that all parts are separated by at least tolerance."""
    for a,b in combinations(parts, 2):
        if a.distance(b) < tolerance - 1e-6:
            print(f"WARNING: Objects too close ({a.distance(b)}): {a.label or a}, {b.label or b}")


def check_connected(parts):
    """Check that each part is a single connected piece."""
    for part in parts:
        if not len(part.solids()) == 1:
            print(f"WARNING: Disconnected/empty part: {part.label or part}")


# design parameters
prototype_label = "C"
if prototype_label == "A":
    travel = 30  # mm distance the sensors move between 0 and 1
    rod_thickness = 6  # mm
    rack_teeth = 8  # per distance of travel
    pinion_teeth = 12
    clearance = 1.0  # mm - parts closer than this may fuse during MJF printing
    axle_radius = 3
    min_thickness = 3  # nothing should be thinner than this
elif prototype_label == "B":
    travel = 20  # mm distance the sensors move between 0 and 1
    rod_thickness = 5  # mm
    rack_teeth = 6  # per distance of travel
    pinion_teeth = 10
    clearance = 0.7  # mm - parts closer than this may fuse during MJF printing
    axle_radius = 2
    min_thickness = 2  # nothing should be thinner than this
else:
    travel = 15  # mm distance the sensors move between 0 and 1
    rod_thickness = 4  # mm
    rack_teeth = 6  # per distance of travel
    pinion_teeth = 10
    clearance = 0.5  # mm - parts closer than this may fuse during MJF printing
    axle_radius = 2
    min_thickness = 2  # nothing should be thinner than this

peg_height_factor = 1
peg_separation_factor = 1
num_pegs = 1
peg_values = [0] * num_pegs
peg_values[0] = 0
temp_peg_values = [1] * num_pegs
temp_peg_values[0] = 0.25
peg_foot_radius = 3
track_thickness = 4
sensor_clearance = clearance * 3
updater_rod_thickness = 5
temp_track_offset = travel * 6

# implications
rack_pitch = travel / rack_teeth
module = rack_pitch / math.pi
rack_movement = rack_teeth  # how many teeth to move along?
axle_hole_radius = axle_radius + clearance
peg_radius = travel / 2 - clearance
peg_height = peg_radius * peg_height_factor
sensor_diag = travel * 2
sensor_height = peg_height + updater_rod_thickness + sensor_clearance
actuator_diag = travel * 3
slot_width = peg_foot_radius * 2 + clearance * 2
slot_length = travel * 2
track_width = travel * 5
peg_separation = sensor_diag * peg_separation_factor

pinion = SpurGear(number_of_teeth=pinion_teeth, module=module, height=rod_thickness, backlash=clearance / 2)
rack = InvoluteRack(number_of_teeth=rack_teeth, module=module, height=rod_thickness, backlash=clearance / 2)
rack.mesh_to(pinion, target_dir=LEFT, offset=-rack_teeth / 2, backlash=clearance * 1.2, angle_bias=0)
pinion_part = pinion.build_part()
rack_part = rack.build_part()

# make a hole in the pinion for the axle
if pinion.r_base - axle_hole_radius < min_thickness:
    print("WARNING: Gear too small for safe axle")
hole_obj = pinion.center_location_top * Hole(radius=axle_hole_radius, depth=rod_thickness)
pinion_part = pinion_part.cut(hole_obj)

# make rack into a rod of the correct thickness
rack_base_height = rack_part.edges().filter_by(Axis.X)[0].length
rack_base = rack_part.faces().sort_by(Axis.X)[0]
rack_part += extrude(rack_base, amount=rod_thickness - rack_base_height)
rack_end1 = rack_part.faces().sort_by(Axis.Y)[0]
rack_part += extrude(rack_end1, amount=travel + rod_thickness * 2)
rack_end2 = rack_part.faces().sort_by(Axis.Y)[-1]
rack_part += extrude(rack_end2, amount=travel + rod_thickness * 2)

# add end stoppers to the rod
rack_part += Box(rod_thickness * 2, rod_thickness - clearance, rod_thickness).translate((rack_end1.center().X, travel + rod_thickness * 1.5 + clearance / 2, rod_thickness / 2))
rack_part += Box(rod_thickness * 2, rod_thickness - clearance, rod_thickness).translate((rack_end1.center().X, -(travel * 2 + rod_thickness * 1.5 + clearance / 2), rod_thickness / 2))

# make an axle to hold the pinion
axle_length = rod_thickness + clearance * 2
axle = Cylinder(radius=axle_radius, height=axle_length)
axle.location = Pos(0, 0, rod_thickness / 2)

# make a sleeve to stop the pinion from sliding off the axle
pinion_sleeve = Box(axle_radius * 2, pinion.r_base * 6, rod_thickness / 2).translate((0, 0, rod_thickness * 1.25 + clearance))
pinion_sleeve += Box(axle_radius * 2, rod_thickness, rod_thickness + clearance * 2).translate((0, pinion.r_base * 3 - rod_thickness / 2, rod_thickness / 2))
pinion_sleeve += Box(axle_radius * 2, rod_thickness, rod_thickness + clearance * 2).translate((0, -(pinion.r_base * 3 - rod_thickness / 2), rod_thickness / 2))

# make sleeves to support the rod
sleeve_sketch = Plane.XZ * Rectangle(rod_thickness * 2, rod_thickness * 2)
sleeve_sketch -= offset(sleeve_sketch, amount=-(rod_thickness / 2 - clearance))
sleeve1 = extrude(sleeve_sketch, amount = rod_thickness)
sleeve1.location = Pos(rack_end1.center())
sleeve2 = sleeve1.located(Pos(rack_end2.center() +
                              (0, travel + rod_thickness, 0)))

# make a back piece to join the sleeves to the axle
back_height = axle_radius - sleeve1.faces().sort_by(Axis.X)[0].center().X
back_width = travel * 2 + rod_thickness * 4
back_thickness = rod_thickness / 2
back = Box(back_height, back_width, back_thickness)
back.location = Pos(-back_height / 2 + axle_radius, 0, -(back_thickness /2 + clearance))

support = back + axle + pinion_sleeve + sleeve1 + sleeve2

track_sketch = Rectangle(peg_separation * (num_pegs + 1), temp_track_offset) - \
    GridLocations(peg_separation, 0, num_pegs, 1) * \
    SlotOverall(width = slot_length + slot_width, height = slot_width, rotation=90)
track1 = extrude(track_sketch, track_thickness)
track2 = track1.translate((0, -temp_track_offset, 0))
track_foot = Box(updater_rod_thickness, updater_rod_thickness, updater_rod_thickness)
#track_foot -= Box(updater_rod_thickness - 4, updater_rod_thickness - 4, updater_rod_thickness)
track_feet = GridLocations(travel * 3.5, travel * 4, 2, 2)\
      * track_foot.translate((0, 0, -updater_rod_thickness / 2 ))
#track = track1 + track2 + track_feet
track = track1 + track_feet
track.label = "track"

parts = [track]
track_parts = [track]

for peg_idx in range(num_pegs):
    peg_head = Cylinder(peg_radius, peg_height)
    peg_head = peg_head.translate((0, 0, track_thickness + peg_height / 2 + clearance))
    peg_foot = Cylinder(peg_foot_radius, track_thickness + clearance * 2).\
        translate((0, 0, track_thickness / 2))
    peg_root = Cylinder(peg_radius, peg_height / 2)
    peg_root = peg_root.translate((0, 0, - (peg_height / 4 + clearance)))
    peg = peg_head + peg_foot + peg_root
    peg = peg.translate(\
        (peg_separation * (peg_idx - (num_pegs - 1) / 2),\
        0,\
        0))
    temp_peg = peg.translate((0, -temp_track_offset, 0))
    temp_peg = temp_peg.translate(\
        (0,\
        -slot_length / 2 + slot_length * temp_peg_values[peg_idx],\
        0))
    temp_peg.label = f"temp_peg.{peg_idx:03d}"
    #parts.append(temp_peg)
    #track_parts.append(temp_peg)
    peg = peg.translate(\
        (0,\
        -slot_length / 2 + slot_length * peg_values[peg_idx],\
        0))
    peg.label = f"peg.{peg_idx:03d}"
    parts.append(peg)
    track_parts.append(peg)

updater_x = 0
updater_y = 0
#updater_x = peg_separation / 2  # move to check it fits between two pegs
#updater_y = travel / 2
#updater_x = peg_separation  # move to next peg
#updater_y = travel

sensor = Box(sensor_diag / math.sqrt(2), sensor_diag / math.sqrt(2), sensor_height)
sensor -= Box(sensor_diag / math.sqrt(2) - 4, sensor_diag / math.sqrt(2) - 4, sensor_height)\
    .translate((0, 0, -2))
sensor = sensor.rotate(Axis.Z, 45)
updater_rod_center_z = sensor_height / 2 - updater_rod_thickness / 2
updater_rod = Box(updater_rod_thickness,
                  #travel * 3 + track_width + temp_track_offset, \
                  travel * 3 + track_width,\
                   updater_rod_thickness)\
    .translate((0, \
                #-track_width / 2 - travel / 2, \
                0, \
                updater_rod_center_z))
updater_rod += Box( updater_rod_thickness * 2, updater_rod_thickness, updater_rod_thickness)\
    .translate((0, travel * 2 - clearance, updater_rod_center_z))
updater_rod += Box( updater_rod_thickness * 2, updater_rod_thickness, updater_rod_thickness)\
    .translate((0, -travel * 2 + clearance, updater_rod_center_z))
actuator1 = Box(actuator_diag / math.sqrt(2), actuator_diag / math.sqrt(2), sensor_height, rotation=(0, 0, 45))\
    - Box(actuator_diag, actuator_diag / 2, sensor_height).translate((0, actuator_diag / 4, 0))
actuator1 -= offset(actuator1, amount=-2).translate((0, 0, -2))
actuator1 = actuator1.translate((0, (-temp_track_offset) + travel * 2 , 0))
actuator2 = Box(actuator_diag / math.sqrt(2), actuator_diag / math.sqrt(2), sensor_height, rotation=(0, 0, 45))\
    - Box(actuator_diag, actuator_diag / 2, sensor_height).translate((0, -actuator_diag / 4, 0))
actuator2 -= offset(actuator2, amount=-2).translate((0, 0, -2))
actuator2 = actuator2.translate((0, (-temp_track_offset) - travel * 2, 0))
actuator = actuator1 + actuator2
sensor_z = track_thickness + sensor_height / 2 + clearance * 2
actuator = actuator.translate((0, travel * 5.5, sensor_z))

corrector = Box(travel / math.sqrt(2), travel / math.sqrt(2), sensor_height, rotation=(0, 0, 45))
corrector1 = corrector.translate((peg_separation, 0, sensor_z))
corrector2 = corrector.translate((-peg_separation, 0, sensor_z))

#updater = sensor + updater_rod + actuator
updater = sensor + updater_rod
updater = updater.translate((0, -travel / 2, sensor_z))
updater_rod_center_z += sensor_z
updater.label = "updater"

updater_sleeve = Box(updater_rod_thickness * 2, updater_rod_thickness, updater_rod_thickness * 2)\
    - Box(updater_rod_thickness + clearance * 2, updater_rod_thickness, updater_rod_thickness + clearance * 2)
updater_sleeve = updater_sleeve.translate((updater.center().X, -temp_track_offset / 2, updater_rod_center_z))

edge_slider1 = Box(peg_separation * 2, updater_rod_thickness * 2, updater_rod_thickness * 3 + track_thickness)
edge_slider2 = edge_slider1.translate((0, \
                                       #-1.5 * temp_track_offset, \
                                       -0.5 * temp_track_offset, \
                                        track_thickness / 2 + updater_rod_thickness + updater_rod_thickness / 3 - updater_rod_thickness / 2))
edge_slider1 = edge_slider1.translate((0, temp_track_offset / 2, track_thickness / 2 + updater_rod_thickness + updater_rod_thickness / 3 - updater_rod_thickness / 2))
edge_slider1 -= offset(track, amount=clearance)
edge_slider2 -= offset(track, amount=clearance)
#edge_slider1 -= offset(updater, amount=clearance)
#edge_slider2 -= offset(updater, amount=clearance)
carriage_handle = Box(updater_rod_thickness * 2, \
                      #temp_track_offset * 2 + updater_rod_thickness * 2, \
                      temp_track_offset + updater_rod_thickness * 2, \
                      updater_rod_thickness)
carriage_handle += Box(peg_separation * 2, \
                      #temp_track_offset * 2 + updater_rod_thickness * 2, \
                      updater_rod_thickness * 2, \
                      updater_rod_thickness)
carriage_handle = carriage_handle.translate((0, \
                #-temp_track_offset / 2, \
                0, \
                updater_rod_thickness * 3 + clearance * 2))
#carriage = carriage_handle + edge_slider1 + edge_slider2  # + updater_sleeve
carriage = carriage_handle + edge_slider1 + edge_slider2 + actuator + corrector1 + corrector2
carriage = carriage.translate((-peg_separation, 0, 0))
carriage.label = "carriage"

carriage = carriage.translate((updater_x, 0, 0))  # carriage moves with the updater
updater = updater.translate((updater_x, updater_y, 0))
#parts.append(updater)
parts.append(carriage)

#carriage_parts = [carriage, updater]
carriage_parts = [carriage]

check_proximity(parts, tolerance=clearance)
check_connected(parts)
whole_track = reduce(lambda a, b: a + b, track_parts)
whole_carriage = reduce(lambda a, b: a + b, carriage_parts)
export_stl(whole_track, f"track_test_{prototype_label}.stl")
export_stl(whole_carriage, f"carriage_test_{prototype_label}.stl")


if True:
    #show(parts)
    for part in parts:
        part_to_blender(part, tolerance=clearance)  # TODO: tolerance parameter doesn't seem to work
else:
    group = AnimationGroup(
        children={"rack": rack_part,
                "pinion": pinion_part,
                "support": support},
        label="assembly"
    )

    steps = 60
    time_track = np.linspace(0, 5, steps + 1)
    y_positions = np.linspace(0, travel, steps + 1)
    pinion_rotation = -360 * rack_movement / pinion_teeth
    rotation_track = np.linspace(0, pinion_rotation, steps + 1)

    # check tolerances and export to STL
    check_proximity(group.children, tolerance=clearance)
    check_connected(group.children)
    whole = reduce(lambda a, b: a + b, group.children)
    export_stl(whole, f"rack_pinion_test_{prototype_label}.stl")

    show(group)
    animation = Animation()
    animation.add_track("/assembly/rack", "ty", time_track, normalize_track(y_positions))
    animation.add_track("/assembly/pinion", "rz", time_track, normalize_track(rotation_track))
    animation.animate(speed=1)
