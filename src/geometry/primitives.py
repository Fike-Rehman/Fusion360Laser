import adsk.core
import adsk.fusion
import math


def draw_center_rectangle(sketch, width_mm, height_mm):
    """
    Draw a rectangle centered at the sketch origin.

    Parameters:
        sketch: Fusion 360 Sketch object.
        width_mm: Rectangle width in millimeters.
        height_mm: Rectangle height in millimeters.
    """

    # Fusion's internal length unit is centimeters.
    half_width = width_mm / 20.0
    half_height = height_mm / 20.0

    bottom_left = adsk.core.Point3D.create(
        -half_width, -half_height, 0
    )

    top_right = adsk.core.Point3D.create(
        half_width, half_height, 0
    )

    lines = sketch.sketchCurves.sketchLines

    lines.addTwoPointRectangle(bottom_left, top_right)

def draw_front_rounded_rectangle(sketch, width_mm, depth_mm, radius_mm):
    """Draw a centered outline with all four corners rounded."""

    if not 0 < radius_mm < min(width_mm, depth_mm) / 2:
        raise ValueError("Corner radius is too large or must be positive.")

    half_width = width_mm / 20.0
    half_depth = depth_mm / 20.0
    radius = radius_mm / 10.0

    def point(x, y):
        return adsk.core.Point3D.create(x, y, 0)

    lines = sketch.sketchCurves.sketchLines
    arcs = sketch.sketchCurves.sketchArcs

    front_left = arcs.addByCenterStartSweep(
        point(-half_width + radius, -half_depth + radius),
        point(-half_width, -half_depth + radius),
        math.pi / 2,
    )

    front_right = arcs.addByCenterStartSweep(
        point(half_width - radius, -half_depth + radius),
        point(half_width - radius, -half_depth),
        math.pi / 2,
    )

    rear_right = arcs.addByCenterStartSweep(
        point(half_width - radius, half_depth - radius),
        point(half_width, half_depth - radius),
        math.pi / 2,
    )

    rear_left = arcs.addByCenterStartSweep(
        point(-half_width + radius, half_depth - radius),
        point(-half_width + radius, half_depth),
        math.pi / 2,
    )

    lines.addByTwoPoints(
        front_left.endSketchPoint, front_right.startSketchPoint
    )
    lines.addByTwoPoints(
        front_right.endSketchPoint, rear_right.startSketchPoint
    )
    lines.addByTwoPoints(
        rear_right.endSketchPoint, rear_left.startSketchPoint
    )
    lines.addByTwoPoints(
        rear_left.endSketchPoint, front_left.startSketchPoint
    )

def create_panel(
    parent,
    name,
    width_mm,
    depth_mm,
    height_mm,
    x_mm=0,
    y_mm=0,
    z_mm=0,
    rotation_x_deg=0,
    front_corner_radius_mm=0,
):
    """Create a rectangular panel component. All dimensions are in mm."""

    transform = adsk.core.Matrix3D.create()
    transform.setToRotation(
        math.radians(rotation_x_deg),
        adsk.core.Vector3D.create(1, 0, 0),
        adsk.core.Point3D.create(0, 0, 0),
    )
    transform.translation = adsk.core.Vector3D.create(
        x_mm / 10,
        y_mm / 10,
        z_mm / 10,
    )

    occurrence = parent.occurrences.addNewComponent(transform)
    component = occurrence.component
    component.name = name

    sketch = component.sketches.add(component.xYConstructionPlane)
    sketch.name = f"{name} Footprint"

    if front_corner_radius_mm > 0:
        draw_front_rounded_rectangle(
            sketch, width_mm, depth_mm, front_corner_radius_mm
        )
    else:
        draw_center_rectangle(sketch, width_mm, depth_mm)

    profile = sketch.profiles.item(0)
    extrusion = component.features.extrudeFeatures.addSimple(
        profile,
        adsk.core.ValueInput.createByString(f"{height_mm} mm"),
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
    )

    if extrusion is None:
        raise RuntimeError(f"Fusion could not create {name}.")

    extrusion.name = f"{name} Extrusion"

    return component

def cut_entrance_hole(component, diameter_mm, center_z_mm, thickness_mm):
    """Cut through a panel centered on its local XZ plane."""

    sketch = component.sketches.add(component.xZConstructionPlane)
    sketch.name = "Entrance Hole Sketch"

    # Convert a point in component coordinates into sketch coordinates.
    center = sketch.modelToSketchSpace(
        adsk.core.Point3D.create(0, 0, center_z_mm / 10)
    )

    sketch.sketchCurves.sketchCircles.addByCenterRadius(
        center,
        diameter_mm / 20,  # Diameter in mm -> radius in cm.
    )

    extrudes = component.features.extrudeFeatures
    cut_input = extrudes.createInput(
        sketch.profiles.item(0),
        adsk.fusion.FeatureOperations.CutFeatureOperation,
    )

    # Cut both ways from the panel's midplane.
    # True means the distance is the total length across both directions.
    cut_input.setSymmetricExtent(
        adsk.core.ValueInput.createByString(f"{thickness_mm + 2} mm"),
        True,
    )

    # Restrict the cut to this panel's body.
    cut_input.participantBodies = [component.bRepBodies.item(0)]

    cut = extrudes.add(cut_input)
    if cut is None:
        raise RuntimeError("Fusion could not cut the entrance hole.")

    cut.name = "Entrance Hole Cut"
    sketch.isVisible = False

    return cut

def create_roof_cavity(
    parent,
    name,
    width_mm,
    depth_mm,
    wall_mm,
    front_height_mm,
    slope_deg,
    base_z_mm,
    ):
    """Create an open-bottom shell with a sloping top. Dimensions in mm."""

    if wall_mm <= 0 or min(width_mm, depth_mm) <= 2 * wall_mm:
        raise ValueError("Invalid cavity dimensions or wall thickness.")

    rear_height_mm = (
        front_height_mm
        + depth_mm * math.tan(math.radians(slope_deg))
    )

    if min(front_height_mm, rear_height_mm) <= 0:
        raise ValueError("Cavity heights must be positive.")

    transform = adsk.core.Matrix3D.create()
    transform.translation = adsk.core.Vector3D.create(
        0, 0, base_z_mm / 10
    )

    occurrence = parent.occurrences.addNewComponent(transform)
    component = occurrence.component
    component.name = name

    # Draw the wedge's side profile in local component coordinates.
    side_sketch = component.sketches.add(
        component.yZConstructionPlane
    )
    side_sketch.name = f"{name} Side Profile"

    def side_point(y_mm, z_mm):
        return side_sketch.modelToSketchSpace(
            adsk.core.Point3D.create(0, y_mm / 10, z_mm / 10)
        )

    points = [
        side_point(-depth_mm / 2, 0),
        side_point(depth_mm / 2, 0),
        side_point(depth_mm / 2, rear_height_mm),
        side_point(-depth_mm / 2, front_height_mm),
    ]

    lines = side_sketch.sketchCurves.sketchLines
    for index in range(len(points)):
        lines.addByTwoPoints(
            points[index],
            points[(index + 1) % len(points)],
        )

    extrudes = component.features.extrudeFeatures

    wedge_input = extrudes.createInput(
        side_sketch.profiles.item(0),
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
    )
    wedge_input.setSymmetricExtent(
        adsk.core.ValueInput.createByString(f"{width_mm} mm"),
        True,
    )

    wedge = extrudes.add(wedge_input)
    if wedge is None:
        raise RuntimeError("Could not create the cavity wedge.")

    wedge.name = f"{name} Solid Wedge"
    body = wedge.bodies.item(0)

    # Remove the center through the entire height.
    opening_sketch = component.sketches.add(
        component.xYConstructionPlane
    )
    opening_sketch.name = f"{name} Opening"

    draw_center_rectangle(
        opening_sketch,
        width_mm - 2 * wall_mm,
        depth_mm - 2 * wall_mm,
    )

    cut_input = extrudes.createInput(
        opening_sketch.profiles.item(0),
        adsk.fusion.FeatureOperations.CutFeatureOperation,
    )

    # Half of this symmetric distance extends above the base plane.
    cut_distance_mm = 2 * (
        max(front_height_mm, rear_height_mm) + 1
    )
    cut_input.setSymmetricExtent(
        adsk.core.ValueInput.createByString(
            f"{cut_distance_mm} mm"
        ),
        True,
    )
    cut_input.participantBodies = [body]

    cut = extrudes.add(cut_input)
    if cut is None:
        raise RuntimeError("Could not hollow the cavity.")

    cut.name = f"{name} Hollow Interior"
    body.name = name
    side_sketch.isVisible = False
    opening_sketch.isVisible = False

    return component

def add_cavity_mounting_tabs(
    component,
    width_mm,
    depth_mm,
    wall_mm,
    tab_width_mm,
    tab_projection_mm,
    tab_thickness_mm,
    hole_diameter_mm,
    ):
    """Add four internal mounting tabs at the cavity's base."""

    inner_half_width = width_mm / 2 - wall_mm
    inner_half_depth = depth_mm / 2 - wall_mm

    # Leave 10 mm between each tab and the adjacent side wall.
    x_offset_mm = inner_half_width - 10 - tab_width_mm / 2

    # Extend into the existing wall to ensure a solid join.
    overlap_mm = min(1.0, wall_mm / 2)

    if (
        min(tab_width_mm, tab_projection_mm, tab_thickness_mm) <= 0
        or not 0 < hole_diameter_mm < min(
            tab_width_mm, tab_projection_mm
        )
        or x_offset_mm <= tab_width_mm / 2
        or tab_projection_mm >= inner_half_depth
    ):
        raise ValueError("Mounting tabs do not fit the cavity.")

    extrudes = component.features.extrudeFeatures

    def point(x_mm, y_mm):
        return adsk.core.Point3D.create(x_mm / 10, y_mm / 10, 0)

    for end_name, y_sign in (("Front", -1), ("Back", 1)):
        for side_name, x_sign in (("Left", -1), ("Right", 1)):
            label = f"{end_name} {side_name} Mount"
            center_x_mm = x_sign * x_offset_mm

            # Tab starts inside the wall and projects into the cavity.
            root_y_mm = y_sign * (
                inner_half_depth + overlap_mm
            )
            tip_y_mm = y_sign * (
                inner_half_depth - tab_projection_mm
            )

            tab_sketch = component.sketches.add(
                component.xYConstructionPlane
            )
            tab_sketch.name = f"{label} Tab Sketch"

            tab_sketch.sketchCurves.sketchLines.addTwoPointRectangle(
                point(
                    center_x_mm - tab_width_mm / 2,
                    min(root_y_mm, tip_y_mm),
                ),
                point(
                    center_x_mm + tab_width_mm / 2,
                    max(root_y_mm, tip_y_mm),
                ),
            )

            tab = extrudes.addSimple(
                tab_sketch.profiles.item(0),
                adsk.core.ValueInput.createByString(
                    f"{tab_thickness_mm} mm"
                ),
                adsk.fusion.FeatureOperations.JoinFeatureOperation,
            )
            if tab is None:
                raise RuntimeError(f"Could not create {label} tab.")

            tab.name = f"{label} Tab"
            tab_sketch.isVisible = False

            # Center the hole in the projecting portion of the tab.
            hole_y_mm = y_sign * (
                inner_half_depth - tab_projection_mm / 2
            )

            hole_sketch = component.sketches.add(
                component.xYConstructionPlane
            )
            hole_sketch.name = f"{label} Hole Sketch"

            hole_sketch.sketchCurves.sketchCircles.addByCenterRadius(
                point(center_x_mm, hole_y_mm),
                hole_diameter_mm / 20,
            )

            cut_input = extrudes.createInput(
                hole_sketch.profiles.item(0),
                adsk.fusion.FeatureOperations.CutFeatureOperation,
            )
            cut_input.setSymmetricExtent(
                adsk.core.ValueInput.createByString(
                    f"{2 * (tab_thickness_mm + 1)} mm"
                ),
                True,
            )
            cut_input.participantBodies = [
                component.bRepBodies.item(0)
            ]

            cut = extrudes.add(cut_input)
            if cut is None:
                raise RuntimeError(f"Could not cut {label} hole.")

            cut.name = f"{label} Screw Clearance"
            hole_sketch.isVisible = False

    if component.bRepBodies.count != 1:
        raise RuntimeError("Cavity and tabs should form one body.")

def add_roof_mounting_tabs(
    component,
    width_mm,
    depth_mm,
    wall_mm,
    front_height_mm,
    slope_deg,
    tab_length_mm,
    tab_projection_mm,
    tab_thickness_mm,
    ):
    """Add four solid upper tabs for later heat-set insert pockets."""

    slope = math.tan(math.radians(slope_deg))
    inner_half_width = width_mm / 2 - wall_mm
    inner_half_depth = depth_mm / 2 - wall_mm

    overlap_mm = min(1.0, wall_mm / 2)
    extrusion_width_mm = tab_projection_mm + overlap_mm

    # Two stations along each side, clear of the bottom mounting tabs.
    y_offset_mm = depth_mm / 4

    if (
        min(tab_length_mm, tab_projection_mm, tab_thickness_mm) <= 0
        or tab_projection_mm >= inner_half_width
        or y_offset_mm + tab_length_mm / 2 >= inner_half_depth
    ):
        raise ValueError("Upper mounting tabs do not fit the cavity.")

    def roof_height(y_mm):
        return front_height_mm + (y_mm + depth_mm / 2) * slope

    extrudes = component.features.extrudeFeatures
    planes = component.constructionPlanes

    for side_name, x_sign in (("Left", -1), ("Right", 1)):
        # Center the extrusion between the inner tip and wall overlap.
        center_x_mm = x_sign * (
            inner_half_width
            + (overlap_mm - tab_projection_mm) / 2
        )

        plane_input = planes.createInput()
        plane_input.setByOffset(
            component.yZConstructionPlane,
            adsk.core.ValueInput.createByString(
                f"{center_x_mm} mm"
            ),
        )
        plane = planes.add(plane_input)
        plane.name = f"{side_name} Roof Tab Plane"

        for end_name, y_sign in (("Front", -1), ("Back", 1)):
            label = f"{side_name} {end_name} Roof Mount"
            center_y_mm = y_sign * y_offset_mm

            y_front_mm = center_y_mm - tab_length_mm / 2
            y_back_mm = center_y_mm + tab_length_mm / 2

            z_front_mm = roof_height(y_front_mm)
            z_back_mm = roof_height(y_back_mm)

            if min(z_front_mm, z_back_mm) <= tab_thickness_mm:
                raise ValueError("Roof tab extends below the cavity.")

            sketch = component.sketches.add(plane)
            sketch.name = f"{label} Profile"

            def point(y_mm, z_mm):
                return sketch.modelToSketchSpace(
                    adsk.core.Point3D.create(
                        center_x_mm / 10,
                        y_mm / 10,
                        z_mm / 10,
                    )
                )

            points = [
                point(y_front_mm, z_front_mm - tab_thickness_mm),
                point(y_back_mm, z_back_mm - tab_thickness_mm),
                point(y_back_mm, z_back_mm),
                point(y_front_mm, z_front_mm),
            ]

            lines = sketch.sketchCurves.sketchLines
            for index in range(4):
                lines.addByTwoPoints(
                    points[index],
                    points[(index + 1) % 4],
                )

            tab_input = extrudes.createInput(
                sketch.profiles.item(0),
                adsk.fusion.FeatureOperations.JoinFeatureOperation,
            )
            tab_input.setSymmetricExtent(
                adsk.core.ValueInput.createByString(
                    f"{extrusion_width_mm} mm"
                ),
                True,
            )

            tab = extrudes.add(tab_input)
            if tab is None:
                raise RuntimeError(f"Could not create {label}.")

            tab.name = label
            sketch.isVisible = False

            plane.isLightBulbOn = False

    if component.bRepBodies.count != 1:
        raise RuntimeError("Cavity and roof tabs should form one body.")  



def cut_circle_pattern(
    component,
    sketch_plane,
    centers_mm,
    diameter_mm,
    reach_mm,
    name,
):
    """Cut circles normal to a plane, reaching reach_mm on each side."""

    sketch = component.sketches.addWithoutEdges(sketch_plane)
    sketch.name = f"{name} Sketch"

    for x_mm, y_mm, z_mm in centers_mm:
        center = sketch.modelToSketchSpace(
            adsk.core.Point3D.create(
                x_mm / 10, y_mm / 10, z_mm / 10
            )
        )
        sketch.sketchCurves.sketchCircles.addByCenterRadius(
            center,
            diameter_mm / 20,
        )

    if sketch.profiles.count != len(centers_mm):
        raise RuntimeError(f"Unexpected profile count for {name}.")

    profiles = adsk.core.ObjectCollection.create()
    for profile in sketch.profiles:
        profiles.add(profile)

    extrudes = component.features.extrudeFeatures
    cut_input = extrudes.createInput(
        profiles,
        adsk.fusion.FeatureOperations.CutFeatureOperation,
    )
    cut_input.setSymmetricExtent(
        adsk.core.ValueInput.createByString(f"{2 * reach_mm} mm"),
        True,
    )
    cut_input.participantBodies = [component.bRepBodies.item(0)]

    cut = extrudes.add(cut_input)
    if cut is None:
        raise RuntimeError(f"Could not create {name}.")

    cut.name = name
    sketch.isVisible = False
    return cut


def add_roof_fastener_holes(
    cavity,
    roof,
    cavity_width_mm,
    cavity_depth_mm,
    cavity_wall_mm,
    tab_projection_mm,
    tab_thickness_mm,
    front_height_mm,
    slope_deg,
    roof_center_y_mm,
    roof_thickness_mm,
    pocket_diameter_mm,
    pocket_depth_mm,
    screw_clearance_mm,
    ):
    """Cut insert pockets and aligned roof holes in local coordinates."""

    angle = math.radians(slope_deg)
    slope = math.tan(angle)

    # Tab thickness is vertical; pocket depth follows the roof normal.
    normal_tab_thickness_mm = tab_thickness_mm * math.cos(angle)
    if not 0 < pocket_depth_mm < normal_tab_thickness_mm - 1:
        raise ValueError("Insert pocket leaves too little tab material.")

    x_offset_mm = (
        cavity_width_mm / 2
        - cavity_wall_mm
        - tab_projection_mm / 2
    )
    y_offset_mm = cavity_depth_mm / 4

    cavity_centers = []
    roof_centers = []

    for x_sign in (-1, 1):
        for y_sign in (-1, 1):
            x_mm = x_sign * x_offset_mm
            y_mm = y_sign * y_offset_mm
            z_mm = (
                front_height_mm
                + (y_mm + cavity_depth_mm / 2) * slope
            )

            cavity_centers.append((x_mm, y_mm, z_mm))

            # Roof's local XY plane is its sloping underside.
            roof_local_y_mm = (
                (y_mm - roof_center_y_mm) / math.cos(angle)
            )
            roof_centers.append((x_mm, roof_local_y_mm, 0))

    # Find a planar face lying in the cavity's sloped top plane.
    expected_normal = adsk.core.Vector3D.create(
        0, -math.sin(angle), math.cos(angle)
    )
    top_reference = adsk.core.Point3D.create(
        0,
        0,
        (
            front_height_mm
            + cavity_depth_mm / 2 * slope
        ) / 10,
    )

    top_face = None
    for face in cavity.bRepBodies.item(0).faces:
        plane = adsk.core.Plane.cast(face.geometry)
        if plane is None:
            continue

        if abs(plane.normal.dotProduct(expected_normal)) < 0.999999:
            continue

        offset = plane.origin.vectorTo(top_reference)
        if abs(offset.dotProduct(plane.normal)) < 0.00001:
            top_face = face
            break

    if top_face is None:
        raise RuntimeError("Could not find the cavity's sloping top face.")

    cut_circle_pattern(
        component=cavity,
        sketch_plane=top_face,
        centers_mm=cavity_centers,
        diameter_mm=pocket_diameter_mm,
        reach_mm=pocket_depth_mm,
        name="Roof Insert Pockets",
    )

    cut_circle_pattern(
        component=roof,
        sketch_plane=roof.xYConstructionPlane,
        centers_mm=roof_centers,
        diameter_mm=screw_clearance_mm,
        reach_mm=roof_thickness_mm + 1,
        name="Roof Screw Clearance Holes",
    ) 


def add_cavity_gasket_ledge(
    component,
    width_mm,
    depth_mm,
    wall_mm,
    front_height_mm,
    slope_deg,
    rim_width_mm,
    rim_depth_mm,
):
    """Widen the top rim inward without raising its seating surface."""

    angle = math.radians(slope_deg)
    slope = math.tan(angle)

    # Keep the added ring inside the exterior during the sloped extrusion.
    outer_inset_mm = wall_mm / 3

    if (
        not wall_mm < rim_width_mm < min(width_mm, depth_mm) / 2
        or rim_depth_mm <= 0
        or rim_depth_mm * abs(math.sin(angle)) >= outer_inset_mm
    ):
        raise ValueError("Invalid gasket ledge dimensions.")

    expected_normal = adsk.core.Vector3D.create(
        0, -math.sin(angle), math.cos(angle)
    )
    reference = adsk.core.Point3D.create(
        0,
        0,
        (front_height_mm + depth_mm / 2 * slope) / 10,
    )

    top_face = None
    for face in component.bRepBodies.item(0).faces:
        plane = adsk.core.Plane.cast(face.geometry)
        if plane is None:
            continue

        if abs(plane.normal.dotProduct(expected_normal)) < 0.999999:
            continue

        offset = plane.origin.vectorTo(reference)
        if abs(offset.dotProduct(plane.normal)) < 0.00001:
            top_face = face
            break

    if top_face is None:
        raise RuntimeError("Could not find the cavity's top plane.")

    sketch = component.sketches.addWithoutEdges(top_face)
    sketch.name = "Gasket Ledge Profile"

    def point(x_mm, y_mm):
        z_mm = front_height_mm + (y_mm + depth_mm / 2) * slope
        return sketch.modelToSketchSpace(
            adsk.core.Point3D.create(
                x_mm / 10, y_mm / 10, z_mm / 10
            )
        )

    def draw_outline(inset_mm):
        half_width = width_mm / 2 - inset_mm
        half_depth = depth_mm / 2 - inset_mm

        points = [
            point(-half_width, -half_depth),
            point(half_width, -half_depth),
            point(half_width, half_depth),
            point(-half_width, half_depth),
        ]

        lines = sketch.sketchCurves.sketchLines
        for index in range(4):
            lines.addByTwoPoints(
                points[index],
                points[(index + 1) % 4],
            )

    draw_outline(outer_inset_mm)
    draw_outline(rim_width_mm)

    # The ring has two boundary loops; the center has only one.
    ring_profiles = [
        profile for profile in sketch.profiles
        if profile.profileLoops.count == 2
    ]
    if len(ring_profiles) != 1:
        raise RuntimeError("Could not identify the gasket ledge ring.")

    # Determine which extrusion direction goes down into the cavity.
    origin = sketch.sketchToModelSpace(
        adsk.core.Point3D.create(0, 0, 0)
    )
    above = sketch.sketchToModelSpace(
        adsk.core.Point3D.create(0, 0, 1)
    )
    sketch_normal = origin.vectorTo(above)

    direction = (
        -1 if sketch_normal.dotProduct(expected_normal) > 0 else 1
    )

    ledge = component.features.extrudeFeatures.addSimple(
        ring_profiles[0],
        adsk.core.ValueInput.createByString(
            f"{direction * rim_depth_mm} mm"
        ),
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
    )
    if ledge is None:
        raise RuntimeError("Could not create the gasket ledge.")

    ledge.name = "Gasket Seating Ledge"
    sketch.isVisible = False

    if component.bRepBodies.count != 1:
        raise RuntimeError("Gasket ledge must join the cavity body.")

def add_roof_weather_skirt(
    roof,
    cavity_width_mm,
    cavity_depth_mm,
    roof_center_y_mm,
    slope_deg,
    clearance_mm,
    thickness_mm,
    skirt_depth_mm,
):
    """Join a weather skirt to the roof, outside the cavity walls."""

    angle = math.radians(slope_deg)
    cosine = math.cos(angle)

    if min(clearance_mm, thickness_mm, skirt_depth_mm) <= 0:
        raise ValueError("Skirt dimensions must be positive.")

    # Conservatively allow for the skirt's horizontal shift as it descends.
    if clearance_mm <= skirt_depth_mm * abs(math.sin(angle)):
        raise ValueError("Increase skirt clearance for this slope/depth.")

    inner_width_mm = cavity_width_mm + 2 * clearance_mm
    inner_depth_mm = cavity_depth_mm + 2 * clearance_mm

    outer_width_mm = inner_width_mm + 2 * thickness_mm
    outer_depth_mm = inner_depth_mm + 2 * thickness_mm

    # Use the original roof reference, before the gasket displacement.
    center_y_mm = -roof_center_y_mm / cosine

    sketch = roof.sketches.add(roof.xYConstructionPlane)
    sketch.name = "Roof Weather Skirt Footprint"

    def draw_rectangle(width_mm, horizontal_depth_mm):
        half_width_cm = width_mm / 20
        half_length_cm = horizontal_depth_mm / cosine / 20
        center_y_cm = center_y_mm / 10

        sketch.sketchCurves.sketchLines.addTwoPointRectangle(
            adsk.core.Point3D.create(
                -half_width_cm,
                center_y_cm - half_length_cm,
                0,
            ),
            adsk.core.Point3D.create(
                half_width_cm,
                center_y_cm + half_length_cm,
                0,
            ),
        )

    draw_rectangle(outer_width_mm, outer_depth_mm)
    draw_rectangle(inner_width_mm, inner_depth_mm)

    ring_profiles = [
        profile for profile in sketch.profiles
        if profile.profileLoops.count == 2
    ]
    if len(ring_profiles) != 1:
        raise RuntimeError("Could not identify the weather skirt ring.")

    skirt = roof.features.extrudeFeatures.addSimple(
        ring_profiles[0],
        adsk.core.ValueInput.createByString(
            f"-{skirt_depth_mm} mm"
        ),
        adsk.fusion.FeatureOperations.JoinFeatureOperation,
    )

    if skirt is None:
        raise RuntimeError("Could not create the roof weather skirt.")

    skirt.name = "Roof Weather Skirt"
    sketch.isVisible = False

    if roof.bRepBodies.count != 1:
        raise RuntimeError("Roof and weather skirt should form one body.")

def create_floor_hinge(parent, name, x_mm, y_mm):
    """Simplified N211-334 hinge, open flat beneath the floor.

    Local Z=0 is the underside of the cedar.
    Barrel axis runs along Y, below the wood.
    Dimensions follow the manufacturer's drawing.
    """
    length_mm = 25.4
    open_width_mm = 25.4
    leaf_thickness_mm = 1.016       # 0.040"
    barrel_diameter_mm = 3.81       # 0.150"
    hole_diameter_mm = 3.6576       # 0.144"
    hole_offset_mm = 7.9248        # 0.312" from center

    transform = adsk.core.Matrix3D.create()
    transform.translation = adsk.core.Vector3D.create(
        x_mm / 10, y_mm / 10, 0
    )

    occurrence = parent.occurrences.addNewComponent(transform)
    component = occurrence.component
    component.name = name

    extrudes = component.features.extrudeFeatures
    new_body = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
    radius_mm = barrel_diameter_mm / 2

    # Two separate leaves, with mounting holes.
    for sign, label in ((-1, "Wall Leaf"), (1, "Floor Leaf")):
        sketch = component.sketches.add(
            component.xYConstructionPlane
        )
        sketch.name = f"{label} Sketch"

        x_limits = sorted((
            sign * radius_mm,
            sign * open_width_mm / 2,
        ))

        sketch.sketchCurves.sketchLines.addTwoPointRectangle(
            adsk.core.Point3D.create(
                x_limits[0] / 10, -length_mm / 20, 0
            ),
            adsk.core.Point3D.create(
                x_limits[1] / 10, length_mm / 20, 0
            ),
        )

        for hole_y_mm in (-hole_offset_mm, hole_offset_mm):
            sketch.sketchCurves.sketchCircles.addByCenterRadius(
                adsk.core.Point3D.create(
                    sign * hole_offset_mm / 10,
                    hole_y_mm / 10,
                    0,
                ),
                hole_diameter_mm / 20,
            )

        # Rectangle with two circular holes.
        profile = next(
            (
                sketch.profiles.item(i)
                for i in range(sketch.profiles.count)
                if sketch.profiles.item(i).profileLoops.count == 3
            ),
            None,
        )
        if profile is None:
            raise RuntimeError(f"Could not find {label} profile.")

        feature = extrudes.addSimple(
            profile,
            adsk.core.ValueInput.createByString(
                f"-{leaf_thickness_mm} mm"
            ),
            new_body,
        )
        feature.bodies.item(0).name = label
        sketch.isVisible = False

    # Simplified barrel; individual knuckles and pin omitted.
    sketch = component.sketches.add(
        component.xZConstructionPlane
    )
    sketch.name = "Barrel Sketch"

    center = sketch.modelToSketchSpace(
        adsk.core.Point3D.create(0, 0, -radius_mm / 10)
    )
    sketch.sketchCurves.sketchCircles.addByCenterRadius(
        center, radius_mm / 10
    )

    extrusion_input = extrudes.createInput(
        sketch.profiles.item(0), new_body
    )
    extrusion_input.setSymmetricExtent(
        adsk.core.ValueInput.createByString(f"{length_mm} mm"),
        True,
    )
    feature = extrudes.add(extrusion_input)
    feature.bodies.item(0).name = "Barrel"
    sketch.isVisible = False

    return component

def create_door_arch(
    parent,
    width_mm,
    height_mm,
    band_mm,
    thickness_mm,
    front_surface_y_mm,
):
    """Create an inverted-U trim piece on the front of the box.

    Local sketch X = horizontal; Y = height above the box bottom.
    Extrusion projects outward from the cedar front surface.
    """
    if not 0 < band_mm < width_mm / 2:
        raise ValueError("Arch band must be less than half its width.")
    if height_mm <= width_mm / 2:
        raise ValueError("Arch height must allow straight vertical legs.")
    if thickness_mm <= 0:
        raise ValueError("Arch thickness must be positive.")

    transform = adsk.core.Matrix3D.create()
    transform.setToRotation(
        math.pi / 2,
        adsk.core.Vector3D.create(1, 0, 0),
        adsk.core.Point3D.create(0, 0, 0),
    )
    transform.translation = adsk.core.Vector3D.create(
        0, front_surface_y_mm / 10, 0
    )

    occurrence = parent.occurrences.addNewComponent(transform)
    component = occurrence.component
    component.name = "Door Arch"

    sketch = component.sketches.add(component.xYConstructionPlane)
    sketch.name = "Door Arch - Laser Outline"

    # Sketch geometry uses centimeters.
    outer_radius = width_mm / 20
    inner_radius = (width_mm / 2 - band_mm) / 10
    spring_height = (height_mm - width_mm / 2) / 10

    def point(x, y):
        return adsk.core.Point3D.create(x, y, 0)

    lines = sketch.sketchCurves.sketchLines
    arcs = sketch.sketchCurves.sketchArcs
    center = point(0, spring_height)

    # Both semicircles run from right to left over the top.
    outer_arc = arcs.addByCenterStartSweep(
        center,
        point(outer_radius, spring_height),
        math.pi,
    )
    inner_arc = arcs.addByCenterStartSweep(
        center,
        point(inner_radius, spring_height),
        math.pi,
    )

    # Left leg and its short bottom edge.
    outer_left = lines.addByTwoPoints(
        outer_arc.endSketchPoint,
        point(-outer_radius, 0),
    )
    left_foot = lines.addByTwoPoints(
        outer_left.endSketchPoint,
        point(-inner_radius, 0),
    )
    lines.addByTwoPoints(
        left_foot.endSketchPoint,
        inner_arc.endSketchPoint,
    )

    # Right leg and its short bottom edge.
    inner_right = lines.addByTwoPoints(
        inner_arc.startSketchPoint,
        point(inner_radius, 0),
    )
    right_foot = lines.addByTwoPoints(
        inner_right.endSketchPoint,
        point(outer_radius, 0),
    )
    lines.addByTwoPoints(
        right_foot.endSketchPoint,
        outer_arc.startSketchPoint,
    )

    if sketch.profiles.count != 1:
        raise RuntimeError("Door arch should form one closed profile.")

    extrusion = component.features.extrudeFeatures.addSimple(
        sketch.profiles.item(0),
        adsk.core.ValueInput.createByString(f"{thickness_mm} mm"),
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
    )
    extrusion.name = "Door Arch Thickness"
    extrusion.bodies.item(0).name = "Door Arch"
    sketch.isVisible = False

    return component