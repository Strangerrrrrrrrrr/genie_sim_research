from helper import *

"""
scene_name: table_with_apple_beverage_breakfast
description: A table with an apple, a beverage, and breakfast items placed on it.
"""

def find_tabletop_top_surface(table_shape: Shape) -> Tuple[P, P]:
    """
    Calculates the world coordinates of the tabletop's top surface and its size.

    Args:
        table_shape (Shape): The shape of the table object.

    Returns:
        Tuple[P, P]: A tuple containing the tabletop's center position and its size.
    """
    table_info = get_object_info(table_shape)
    tabletop_subpart_info = get_subpart_info(object_id="table_000", subpart_id="top")

    # The tabletop center in world coordinates
    tabletop_center = table_info["center"] + tabletop_subpart_info["center"]

    # The top surface z-coordinate of the tabletop in world coordinates
    tabletop_top_z = table_info["center"][2] + tabletop_subpart_info["xyz_max"][2]

    # The final tabletop position (center_x, center_y, top_z)
    tabletop_pos = np.array([tabletop_center[0], tabletop_center[1], tabletop_top_z])

    tabletop_size = tabletop_subpart_info["size"]

    return tabletop_pos, tabletop_size


@register()
def place_objects_on_table(table_shape: Shape) -> Shape:
    tabletop_pos, tabletop_size = find_tabletop_top_surface(table_shape)

    def place_object(oid: str, keywords: List[str], position_offset: P) -> Shape:
        object_shape = library_call("usd", oid=oid, keywords=keywords)
        object_size = compute_shape_sizes(object_shape)
        object_position = tabletop_pos + position_offset
        return transform_shape(object_shape, translation_matrix(object_position))

    # Place the apple
    apple_keywords = ["apple", "red", "sphere", "fruit", "left"]
    apple_position = np.array([
        tabletop_pos[0] - 0.1 * tabletop_size[0],
        tabletop_pos[1] - 0.1 * tabletop_size[1],
        tabletop_pos[2]
    ])
    apple_shape = place_object("apple_000", apple_keywords, apple_position)

    # Place the beverage
    beverage_keywords = ["beverage", "blue", "cylinder", "drink", "right"]
    beverage_position = np.array([
        tabletop_pos[0] + 0.1 * tabletop_size[0],
        tabletop_pos[1] - 0.1 * tabletop_size[1],
        tabletop_pos[2]
    ])
    beverage_shape = place_object("beverage_000", beverage_keywords, beverage_position)

    # Place the breakfast
    breakfast_keywords = ["breakfast", "yellow", "cube", "meal", "center"]
    breakfast_position = np.array([
        tabletop_pos[0],
        tabletop_pos[1] + 0.1 * tabletop_size[1],
        tabletop_pos[2]
    ])
    breakfast_shape = place_object("breakfast_000", breakfast_keywords, breakfast_position)

    return concat_shapes(table_shape, apple_shape, beverage_shape, breakfast_shape)


@register()
def table_with_apple_beverage_breakfast() -> Shape:
    # Load the table by usd object_id, default on the ground (z=0.0), keywords are LLM generated to best describe the object
    table_shape = library_call(
        "usd",
        oid="table_000",
        keywords=["workspace_table", "table", "white", "desktop_with_legs"]
    )
    return place_objects_on_table(table_shape)


@register()
def root_scene() -> Shape:
    return table_with_apple_beverage_breakfast()