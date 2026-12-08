# -*- coding: utf-8 -*-
"""
Genere les icones de la toolbox (SVG source + PNG 64 px) - hors Maya.

    pip install cairosvg
    python dev/gen_icons.py

Chaque glyphe est dessine en traits sur une grille 24x24 (style "line icon"),
puis pose sur une pastille arrondie a la couleur de la categorie de l'outil.
Pour ajouter une icone : ajouter une entree dans GLYPHS (meme nom que le champ
`icon` du registry), relancer le script.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from jerem_toolbox import registry  # noqa: E402  (registry n'importe pas Maya)

OUT = os.path.join(ROOT, "jerem_toolbox", "resources", "icons")
SVG_OUT = os.path.join(OUT, "svg")

# --- glyphes : contenu SVG dans un viewBox 0 0 24 24, trait = currentColor
GLYPHS = {
    # ------------------------------------------------------------ outils
    "scene_doctor": '<path d="M2.5 12.5h4l2-5 4 10 2.5-6 1.5 2h5"/>'
                    '<rect x="3" y="3" width="18" height="18" rx="4" opacity=".35"/>',
    "renamer": '<path d="M3 7.5V5h10v2.5M8 5v13M5.5 18h5"/><path d="M15 10h6M15 14h6M15 18h4"/>',
    "scene_setup": '<rect x="9" y="2.5" width="6" height="5" rx="1"/><rect x="2.5" y="16.5" width="6" height="5" rx="1"/>'
                   '<rect x="15.5" y="16.5" width="6" height="5" rx="1"/><path d="M12 7.5v4.5M5.5 16.5V12h13v4.5"/>',
    "setdress_organizer": '<path d="M4 6h10M4 11h7M4 16h4"/><path d="M18 4v15M15 16l3 3 3-3"/>',
    "group_per_asset": '<path d="M12 3l7.5 4.2v8.6L12 20l-7.5-4.2V7.2z"/><path d="M4.5 7.2L12 11.4l7.5-4.2M12 11.4V20"/>',
    "transform_tools": '<path d="M12 2.5v19M2.5 12h19"/><path d="M9.5 5L12 2.5 14.5 5M9.5 19l2.5 2.5 2.5-2.5'
                       'M5 9.5L2.5 12 5 14.5M19 9.5l2.5 2.5-2.5 2.5"/>',
    "asset_layout": '<rect x="2.5" y="9" width="5" height="7" rx="1"/><rect x="9.5" y="6" width="5" height="10" rx="1"/>'
                    '<rect x="16.5" y="11" width="5" height="5" rx="1"/><path d="M2 19.5h20"/>',
    "color_tags": '<circle cx="8" cy="9" r="4.5"/><circle cx="16" cy="9" r="4.5"/><circle cx="12" cy="15.5" r="4.5"/>',
    "texture_builder": '<circle cx="11" cy="12" r="8"/><path d="M3.5 10.5c3 2.5 12 2.5 15 0"/>'
                       '<path d="M7 5.5c-1.5 4 -1 9 2 13" opacity=".6"/><circle cx="20" cy="4.5" r="2"/>',
    "material_unifier": '<circle cx="6" cy="6.5" r="3.5"/><circle cx="6" cy="17.5" r="3.5"/><circle cx="18" cy="12" r="4"/>'
                        '<path d="M9.3 7.8l4.6 2.6M9.3 16.2l4.6-2.6"/>',
    "texture_manager": '<rect x="2.5" y="4" width="19" height="16" rx="2"/><path d="M2.5 16l5-5 4 4 3-3 7 7"/>'
                       '<circle cx="16.5" cy="8.5" r="1.8"/>',
    "roughness_gamma": '<rect x="3" y="3" width="18" height="18" rx="2" opacity=".45"/><path d="M5 19C9 19 10 5 19 5"/>'
                       '<circle cx="11.5" cy="11" r="1.8"/>',
    "shader_preview": '<rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="3" width="8" height="8" rx="1.5" opacity=".6"/>'
                      '<rect x="3" y="13" width="8" height="8" rx="1.5" opacity=".6"/><rect x="13" y="13" width="8" height="8" rx="1.5"/>',
    "tx_converter": '<path d="M3 6h8M7 6v12"/><path d="M13.5 6l7 12M20.5 6l-7 12"/>',
    "light_scatter": '<path d="M6 3.5v3M4.5 5h3M17 6v4M15 8h4M10 14v5M7.5 16.5h5M19 16v3M17.5 17.5h3"/>'
                     '<circle cx="4" cy="12" r="1"/><circle cx="14" cy="3" r="1"/>',
    "light_tools": '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
    "save_incremental": '<path d="M4 3h12l4 4v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z"/><path d="M8 3v5h7V3"/>'
                        '<path d="M12 12.5v6M9 15.5h6"/>',
    "open_scene_folder": '<path d="M2.5 6.5a1.5 1.5 0 0 1 1.5-1.5h5l2 2.5h9a1.5 1.5 0 0 1 1.5 1.5v9.5a1.5 1.5 0 0 1-1.5 1.5H4a1.5 1.5 0 0 1-1.5-1.5z"/>',
    "checklist": '<rect x="4" y="3.5" width="16" height="18" rx="2"/><path d="M9 3.5V2h6v1.5"/>'
                 '<path d="M7.5 10l1.5 1.5 3-3M7.5 16l1.5 1.5 3-3M14 10.5h3M14 16.5h3"/>',
    "export_assets": '<path d="M12 3l7.5 4v9L12 20l-7.5-4V7z" opacity=".5"/><path d="M12 15V4M8 8l4-4 4 4"/>',
    "export_clean": '<path d="M12 3l7.5 4v9L12 20l-7.5-4V7z" opacity=".5"/><path d="M8 12.5l2.7 2.7L16.5 9"/>',
    "thumb_cam": '<rect x="2.5" y="7" width="15" height="11" rx="2"/><path d="M17.5 11l4-2.5v8l-4-2.5"/><circle cx="10" cy="12.5" r="2.5"/>',
    "maya_clipboard": '<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h2"/>',
    "assign_by_name": '<circle cx="6.5" cy="7" r="4"/><path d="M4 6.2c1.5 1 3.5 1 5 0"/>'
                      '<path d="M10.5 9.5l4 4M14.5 9.5v4h-4"/><path d="M15 15l4-2.2 3 1.8v4.2l-4 2.2-3-1.8z"/>',
    "breakup_edges": '<path d="M4 20V8l4-4h12"/><path d="M8 4l1.5 2.5L8 8l2 1.5" opacity=".8"/>'
                     '<path d="M4 8l2.5 1L5 11l2 1.5-2 2" opacity=".8"/><circle cx="14" cy="14" r="1"/>'
                     '<circle cx="17.5" cy="10.5" r=".7"/>',
    "grunge": '<path d="M4 20V4h16v16z" opacity=".45"/><path d="M4 4l3 2.5 2-1 2.5 2L14 5l2.5 2.5L20 6" />'
              '<path d="M9 12c0 1.6-1.2 3-1.2 4.5M14.5 11c0 2 1.3 3.5 1.3 5.5" opacity=".8"/>'
              '<circle cx="11.5" cy="15" r="1"/><circle cx="17" cy="18" r=".7"/>',
    "wetness": '<path d="M8 3c2.5 3.5 4 5.7 4 7.5a4 4 0 0 1-8 0C4 8.7 5.5 6.5 8 3z"/>'
               '<path d="M17 9c1.8 2.5 3 4.2 3 5.5a3 3 0 0 1-6 0c0-1.3 1.2-3 3-5.5z"/><path d="M3 20.5h18" opacity=".6"/>',
    "fog_card": '<path d="M3 9.5c2-1.6 4-1.6 6 0s4 1.6 6 0 4-1.6 6 0"/><path d="M3 14c2-1.6 4-1.6 6 0s4 1.6 6 0 4-1.6 6 0" opacity=".75"/>'
                '<path d="M5 18.5c1.7-1.3 3.3-1.3 5 0s3.3 1.3 5 0" opacity=".5"/><rect x="2.5" y="4" width="19" height="17" rx="2" opacity=".35"/>',
    "fog_volume": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z" opacity=".45"/><path d="M6 10.5c2-1.3 4-1.3 6 0s4 1.3 6 0"/>'
                  '<path d="M6 14.5c2-1.3 4-1.3 6 0s4 1.3 6 0" opacity=".75"/>',
    # ------------------------------------------------------------ actions rapides
    "qa_history": '<path d="M13.5 20.4A8.5 8.5 0 1 1 20.4 10.5"/><path d="M12 7v5l3 2"/><path d="M16.5 16.5l5 5M21.5 16.5l-5 5"/>',
    "qa_freeze": '<path d="M12 2.5v19M3.8 7.2l16.4 9.6M3.8 16.8l16.4-9.6"/><path d="M9.5 4L12 6.5 14.5 4M9.5 20l2.5-2.5 2.5 2.5"/>',
    "qa_pivot_center": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z" opacity=".5"/><circle cx="12" cy="12" r="1.3" stroke-width="2.8"/><path d="M12 7.5v2M12 14.5v2M7.5 12h2M14.5 12h2"/>',
    "qa_pivot_bottom": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z" opacity=".5"/><circle cx="12" cy="18.6" r="1.3" stroke-width="2.8"/><path d="M12 8v6.5M9.5 12l2.5 2.5 2.5-2.5"/>',
    "qa_names": '<path d="M3 18L7.5 6 12 18M4.6 14h5.8"/><path d="M15 11h5M17.5 8.5v5" /><path d="M14 18h7" opacity=".6"/>',
    "qa_isolate": '<path d="M2 12s3.5-6.5 10-6.5S22 12 22 12s-3.5 6.5-10 6.5S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    # ------------------------------------------------------------ categories / UI
    "cat_scene": '<path d="M12 2.5l1.8 4.7 4.7 1.8-4.7 1.8L12 15.5l-1.8-4.7L5.5 9l4.7-1.8z"/>'
                 '<path d="M18.5 15l.9 2.1 2.1.9-2.1.9-.9 2.1-.9-2.1-2.1-.9 2.1-.9zM5 16.5l.6 1.4 1.4.6-1.4.6L5 20.5l-.6-1.4L3 18.5l1.4-.6z"/>',
    "cat_setdress": '<path d="M12 3l7.5 4.2v8.6L12 20l-7.5-4.2V7.2z"/><path d="M4.5 7.2L12 11.4l7.5-4.2M12 11.4V20"/>',
    "cat_shading": '<circle cx="12" cy="12" r="8.5"/><path d="M5 9.5c3.5 3 10.5 3 14 0"/><path d="M12 3.5c-2.5 3-2.5 14 0 17" opacity=".6"/>',
    "cat_lighting": '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
    "cat_pipeline": '<circle cx="5" cy="6" r="2.5"/><circle cx="19" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/>'
                    '<path d="M7.5 6h9M6.3 8.2l4.4 7.5M17.7 8.2l-4.4 7.5"/>',
    "favorites": '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6v.6"/><circle cx="12" cy="17.2" r=".6"/>',
    "win_hypershade": '<circle cx="9" cy="10" r="6"/><path d="M4 8.8c3 2 7 2 10 0"/><rect x="14" y="14" width="7" height="7" rx="1.5"/><path d="M13.5 14l1.5 1.5"/>',
    "win_outliner": '<path d="M4 5h9M8 10h9M8 15h9M12 20h8"/><path d="M5 5v10h3M5 10h3M9 15v5h3"/>',
    "win_attributes": '<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="9" cy="6" r="2"/><circle cx="15" cy="12" r="2"/><circle cx="7" cy="18" r="2"/>',
    "win_render_settings": '<circle cx="12" cy="12" r="3.2"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>',
    "win_render_setup": '<path d="M12 3l9 4.5-9 4.5-9-4.5z"/><path d="M3 12l9 4.5 9-4.5" opacity=".75"/><path d="M3 16.5l9 4.5 9-4.5" opacity=".5"/>',
    "win_arnold_rv": '<rect x="2.5" y="4" width="19" height="14" rx="2"/><path d="M10 8l5 3-5 3z"/><path d="M7 21h10"/>',
    "win_references": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "win_uv_editor": '<rect x="3" y="3" width="18" height="18" rx="1.5"/><path d="M3 12h18M12 3v18"/><rect x="3" y="3" width="9" height="9" opacity=".45"/><rect x="12" y="12" width="9" height="9" opacity=".45"/>',
    "win_node_editor": '<rect x="2.5" y="4" width="7" height="6" rx="1.2"/><rect x="14.5" y="14" width="7" height="6" rx="1.2"/><rect x="14.5" y="4" width="7" height="6" rx="1.2"/><path d="M9.5 7h5M9.5 7c3 0 2 10 5 10"/>',
    "win_script_editor": '<rect x="2.5" y="4" width="19" height="16" rx="2"/><path d="M7 10l3 2.5L7 15M12 15h5"/>',
    "qa_snapshot": '<rect x="3" y="6" width="18" height="14" rx="2"/><path d="M8 6l1.5-2.5h5L16 6"/><circle cx="12" cy="13" r="3.5"/>',
    "qa_group": '<path d="M7 4H4v16h3M17 4h3v16h-3"/><rect x="8.5" y="8" width="7" height="7" rx="1"/><circle cx="12" cy="18.5" r="1"/>',
    "health": '<path d="M12 20.5s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.6a4.3 4.3 0 0 1 7.5 2.7c0 5.6-7.5 10.2-7.5 10.2z"/><path d="M9 12.6l2.2 2.2 4-4"/>',
    "home": '<path d="M3.5 11L12 4l8.5 7"/><path d="M6 9.5V20h12V9.5"/><path d="M10 20v-5.5h4V20" opacity=".7"/>',
    "pin": '<path d="M9 3.5h6l-1 5.5 3.5 3.5h-11L10 9z"/><path d="M12 12.5V21"/>',
    "menu_maya": '<rect x="2.5" y="6" width="14" height="11" rx="1.5" opacity=".55"/><rect x="7.5" y="3" width="14" height="11" rx="1.5"/><path d="M7.5 6.5h14"/>',
    "menu_view": '<rect x="2.5" y="4" width="19" height="13" rx="1.5"/><path d="M8 21h8M12 17v4"/><path d="M12 7.2l3.5 2v4L12 15.2l-3.5-2v-4z" opacity=".8"/>',
    "qa_combine": '<rect x="3" y="3" width="7" height="7" rx="1.2"/><rect x="14" y="3" width="7" height="7" rx="1.2" opacity=".55"/><path d="M6.5 10.5v2.5l5.5 3 5.5-3v-2.5" opacity=".75"/><rect x="8.5" y="15" width="7" height="6" rx="1.2"/>',
    "qa_copy_names": '<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h2"/><path d="M11 12.5h6M11 16h4"/>',
    "view_textures": '<rect x="3" y="3" width="18" height="18" rx="1.5"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18" opacity=".5"/><rect x="3" y="3" width="6" height="6"/><rect x="9" y="9" width="6" height="6"/><rect x="15" y="15" width="6" height="6"/>',
    "view_wireframe": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M4 7.5l8 4.5 8-4.5M12 12v9M4 16.5l8-4.5M20 16.5L12 12" opacity=".6"/>',
    "view_xray": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M4 7.5l8 4.5 8-4.5M12 12v9" stroke-dasharray="2.2 2"/>',
    "view_default_mat": '<circle cx="12" cy="12" r="8.5"/><path d="M6 9c3 3 9 3 12 0" opacity=".5"/>',
    "view_geo_only": '<path d="M12 3l7 4v8l-7 4-7-4V7z"/><path d="M3 21L21 3" opacity=".6"/>',
    "view_lights": '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/>',
    "view_polycount": '<path d="M12 3L21 19H3z"/><path d="M12 3v16M7.5 11h9" opacity=".6"/>',
    "view_frame": '<path d="M3 8V4h4M17 4h4v4M21 16v4h-4M7 20H3v-4"/><rect x="8" y="8" width="8" height="8" rx="1"/>',
    "shader_library": '<path d="M4 4h4v16H4zM9.5 4h4v16h-4z"/><circle cx="18" cy="15" r="3.5"/><path d="M15.2 14c1.6.9 4 .9 5.6 0" opacity=".7"/>',
    "ingest": '<path d="M12 3v10M8 9l4 4 4-4"/><path d="M4 14v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/><path d="M8 17h8" opacity=".6"/>',
    "anti_tiling": '<rect x="3" y="3" width="8" height="8" rx="1"/><rect x="13" y="13" width="8" height="8" rx="1"/><rect x="13" y="3" width="8" height="8" rx="1" transform="rotate(12 17 7)"/><rect x="3" y="13" width="8" height="8" rx="1" transform="rotate(-10 7 17)"/>',
    "uv_tools": '<rect x="3" y="3" width="18" height="18" rx="1.5" opacity=".45"/><path d="M5 16c3-6 11-6 14 0"/><path d="M5 9h14" /><path d="M12 6l0 6" opacity=".6"/>',
    "qa_clip_copy": '<rect x="3" y="4" width="11" height="13" rx="2"/><path d="M14 11h7M18 8l3 3-3 3"/>',
    "qa_clip_paste": '<rect x="10" y="4" width="11" height="13" rx="2"/><path d="M3 11h7M7 8l3 3-3 3"/>',
    "view_presentation": '<rect x="2.5" y="4" width="19" height="13" rx="1.5"/><path d="M8 21h8M12 17v4"/><path d="M7 13l3-3 2 2 4-4" opacity=".7"/>',
    "win_more": '<circle cx="5.5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="18.5" cy="12" r="1.4"/>',
    "recent": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.5 2"/>',
    "reload": '<path d="M20 12a8 8 0 1 1-2.3-5.7"/><path d="M20 4v5h-5"/>',
    "docs": '<path d="M4 4.5A1.5 1.5 0 0 1 5.5 3H19v16H5.5A1.5 1.5 0 0 0 4 20.5z"/><path d="M4 20.5A1.5 1.5 0 0 0 5.5 22H19v-3"/><path d="M8 7.5h7M8 11h5"/>',
    "launch": '<path d="M8 5l11 7-11 7z"/>',
    "cat_modeling": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M4 7.5l8 4.5 8-4.5M12 12v9" opacity=".6"/><circle cx="12" cy="12" r="1.3"/>',
    "ngon_fixer": '<path d="M12 3.5l8 5.8-3 9.2H7l-3-9.2z"/><path d="M12 12V3.5M12 12l8-2.7M12 12l-5 6.5" opacity=".75"/><circle cx="12" cy="12" r="1.2"/>',
    "brick_wall": '<rect x="2.5" y="4" width="19" height="16" rx="1.5"/><path d="M2.5 9.3h19M2.5 14.6h19'
                  'M9 4v5.3M15.5 9.3v5.3M6 9.3v5.3M12 14.6V20M18 14.6V20M15 4v5.3"/>',
    "render_passes": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M9 4v16M15 4v16" opacity=".6"/>'
                     '<circle cx="12" cy="12" r="1.4"/><circle cx="18" cy="16.5" r="1.4"/><circle cx="6" cy="16.5" r="1.4" opacity=".55"/>',
    "examples": '<path d="M4 5.5A1.5 1.5 0 0 1 5.5 4h13A1.5 1.5 0 0 1 20 5.5v13a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 18.5z"/>'
                '<path d="M10 9l5 3-5 3z"/><path d="M4 8h16" opacity=".55"/>',
    "grid_fill": '<circle cx="12" cy="12" r="8.5" stroke-dasharray="2.4 1.6"/><path d="M8 6.5v11M12 3.5v17M16 6.5v11M6.5 8h11M3.5 12h17M6.5 16h11" opacity=".75"/>',
    "crash_test": '<path d="M9 3h6M10 3v6l-5.5 9.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3"/><path d="M7.5 15h9" opacity=".7"/><circle cx="11" cy="18" r=".8"/><circle cx="14" cy="17" r=".6"/>',
    "model_check": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z" opacity=".55"/><path d="M8 12.2l2.7 2.7L16.5 9"/>',
    "chains": '<rect x="3" y="4" width="7" height="5" rx="1.5"/><rect x="14" y="10" width="7" height="5" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/><path d="M10 6.5h3a2 2 0 0 1 2 2V10M14 12.5h-1.5a2 2 0 0 0-2 2V16" opacity=".75"/>',
    "menu_chains": '<rect x="3" y="4" width="7" height="5" rx="1.5"/><rect x="14" y="10" width="7" height="5" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/><path d="M10 6.5h3a2 2 0 0 1 2 2V10M14 12.5h-1.5a2 2 0 0 0-2 2V16" opacity=".75"/>',
    "path_mapper": '<path d="M4 6h6M4 6l2.5-2.5M4 6l2.5 2.5" opacity=".75"/><path d="M20 18h-6M20 18l-2.5-2.5M20 18l-2.5 2.5" opacity=".75"/><path d="M10 6h2a3 3 0 0 1 3 3v6a3 3 0 0 0 3 3"/><circle cx="4" cy="18" r="1.6"/><circle cx="20" cy="6" r="1.6"/>',
    "scene_diff": '<rect x="3" y="4" width="7.5" height="16" rx="1.5"/><rect x="13.5" y="4" width="7.5" height="16" rx="1.5"/><path d="M5.5 8.5h2.5M5.5 12h2.5M16 8.5h3M16 12h3M16 15.5h3" opacity=".8"/><path d="M17.5 14v3" opacity=".8"/>',
    "standin_tools": '<path d="M12 3l7.5 4.2v8.6L12 20l-7.5-4.2V7.2z" stroke-dasharray="2.2 1.8"/><path d="M8.5 12.5h7M12 9v7" opacity=".85"/>',
    "qa_render_region": '<rect x="3" y="5" width="18" height="14" rx="1.5" opacity=".5"/><rect x="8" y="8.5" width="8" height="7" stroke-dasharray="2 1.5"/><circle cx="12" cy="12" r="1.2"/>',
    "qa_sel_material": '<circle cx="9" cy="12" r="5"/><circle cx="16" cy="12" r="5" opacity=".6"/>',
    "qa_sel_size": '<rect x="3" y="9" width="7" height="7" rx="1"/><rect x="14" y="9" width="7" height="7" rx="1"/><path d="M10 6.5h4M10 19h4" opacity=".6"/>',
    "qa_sel_hidden": '<path d="M2.5 12s3.5-6 9.5-6 9.5 6 9.5 6-3.5 6-9.5 6-9.5-6-9.5-6z" opacity=".7"/><path d="M4 20L20 4"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 2.5v2.6M12 18.9v2.6M2.5 12h2.6M18.9 12h2.6M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/><circle cx="12" cy="12" r="6.6" opacity=".55"/>',
    "settings_flat": '<circle cx="12" cy="12" r="3"/><path d="M12 2.5v2.6M12 18.9v2.6M2.5 12h2.6M18.9 12h2.6M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/><circle cx="12" cy="12" r="6.6" opacity=".55"/>',
    "cat_labo": '<path d="M9 3h6M10 3v6l-5.5 9.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3"/><path d="M7.5 15h9" opacity=".7"/>',
    "labo": '<path d="M9 3h6M10 3v6l-5.5 9.5A1.7 1.7 0 0 0 6 21h12a1.7 1.7 0 0 0 1.5-2.5L14 9V3"/><path d="M8 17l2.5-2.5 2 2L16 13" opacity=".8"/>',
    "assign_plus": '<circle cx="9" cy="10" r="5.5"/><path d="M5.5 10c1.5 1.3 5.5 1.3 7 0" opacity=".6"/><path d="M15 15l5 5M20 15v5h-5"/><path d="M17 5v4M15 7h4"/>',
    "qa_assign_plus": '<circle cx="9" cy="10" r="5.5"/><path d="M15 15l5 5M20 15v5h-5"/><path d="M17 5v4M15 7h4"/>',
    "qa_to_origin": '<circle cx="12" cy="12" r="7"/><path d="M12 2.5v4M12 17.5v4M2.5 12h4M17.5 12h4"/><circle cx="12" cy="12" r="1.3" stroke-width="2.8"/>',
    "quick_sets": '<rect x="3" y="5" width="8" height="6" rx="3"/><rect x="13" y="5" width="8" height="6" rx="3" opacity=".7"/><rect x="3" y="13" width="8" height="6" rx="3" opacity=".7"/><path d="M17 13v6M14 16h6"/>',
    "qa_new_set": '<rect x="3" y="8" width="11" height="8" rx="4"/><path d="M18 9v6M15 12h6"/>',
    "settings_io": '<path d="M12 3v11M8 10l4 4 4-4"/><path d="M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
}

TOOL_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="{s}" height="{s}" viewBox="0 0 64 64">
  <defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient></defs>
  <rect x="2" y="2" width="60" height="60" rx="14" fill="url(#g)"/>
  <rect x="2.5" y="2.5" width="59" height="59" rx="13.5" fill="none" stroke="#ffffff" stroke-opacity=".18"/>
  <g transform="translate(12 12) scale(1.6667)" fill="none" stroke="#ffffff" stroke-width="1.7"
     stroke-linecap="round" stroke-linejoin="round">{glyph}</g>
</svg>"""

FLAT_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="{s}" height="{s}" viewBox="0 0 24 24">
  <g fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{glyph}</g>
</svg>"""

LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="{s}" height="{s}" viewBox="0 0 64 64">
  <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#4FC1A6"/><stop offset=".5" stop-color="#61AFEF"/><stop offset="1" stop-color="#C678DD"/></linearGradient></defs>
  <rect x="2" y="2" width="60" height="60" rx="14" fill="#2B2B2B"/>
  <rect x="2" y="2" width="60" height="60" rx="14" fill="none" stroke="url(#g)" stroke-width="3"/>
  <g fill="none" stroke="url(#g)" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">
    <path d="M14 18h18M23 18v18a8 8 0 0 1-8 8"/>
    <path d="M36 18h16M44 18v28"/>
  </g>
</svg>"""

SHELF_CAT_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="{s}" height="{s}" viewBox="0 0 64 64">
  <rect x="2" y="2" width="60" height="60" rx="14" fill="#2B2B2B"/>
  <rect x="2" y="2" width="60" height="60" rx="14" fill="none" stroke="{c}" stroke-width="3"/>
  <g transform="translate(10 10) scale(1.8333)" fill="none" stroke="{c}" stroke-width="2"
     stroke-linecap="round" stroke-linejoin="round">{glyph}</g>
</svg>"""


def shade(hex_color, f):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    if f >= 1:
        r, g, b = (int(c + (255 - c) * (f - 1)) for c in (r, g, b))
    else:
        r, g, b = (int(c * f) for c in (r, g, b))
    return "#%02x%02x%02x" % (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))


def write(name, svg, size):
    import cairosvg
    with open(os.path.join(SVG_OUT, name + ".svg"), "w") as f:
        f.write(svg)
    cairosvg.svg2png(bytestring=svg.encode("utf-8"), write_to=os.path.join(OUT, name + ".png"),
                     output_width=size, output_height=size)


def main():
    for d in (OUT, SVG_OUT):
        if not os.path.isdir(d):
            os.makedirs(d)
    cat_color = {c.id: c.color for c in registry.CATEGORIES}
    done = set()
    # icones d'outils : pastille couleur categorie
    for t in registry.all_tools():
        if t.icon in done:       # une icône partagée garde le style du premier outil (pas d'écrasement)
            continue
        g = GLYPHS.get(t.icon)
        if g is None:
            print("!! pas de glyphe pour", t.icon)
            continue
        col = cat_color.get(t.category, "#888888")
        if t.icon.startswith(("qa_", "view_")) or t.icon == "open_scene_folder" and t.id != "open_scene_folder":
            write(t.icon, FLAT_SVG.format(s=64, c="#DADADA", glyph=g), 64)
        else:
            write(t.icon, TOOL_SVG.format(s=128, c1=shade(col, 1.05), c2=shade(col, 0.62), glyph=g), 128)
        done.add(t.icon)
    # categories : glyphe couleur, fond transparent
    for c in registry.CATEGORIES:
        write(c.icon, FLAT_SVG.format(s=64, c=c.color, glyph=GLYPHS[c.icon]), 64)
        done.add(c.icon)
    for name in [k for k in GLYPHS if k.startswith("win_")]:
        write(name, FLAT_SVG.format(s=64, c="#C8C8C8", glyph=GLYPHS[name]), 64)
    for name, color in (("favorites", "#F0C060"), ("recent", "#61AFEF"), ("help", "#BBBBBB"),
                        ("reload", "#BBBBBB"), ("settings_io", "#BBBBBB"), ("settings_flat", "#BBBBBB"),
                        ("docs", "#BBBBBB"), ("launch", "#FFFFFF"), ("home", "#4FC1A6"), ("pin", "#BBBBBB"),
                        ("menu_maya", "#C8C8C8"), ("menu_view", "#C8C8C8"), ("menu_chains", "#C8C8C8")):
        write(name, FLAT_SVG.format(s=64, c=color, glyph=GLYPHS[name]), 64)
        done.add(name)
    # icone wetness si l'outil n'est pas encore au registry
    if "wetness" not in done:
        write("wetness", TOOL_SVG.format(s=128, c1=shade("#C678DD", 1.05), c2=shade("#C678DD", .62),
                                         glyph=GLYPHS["wetness"]), 128)
    write("logo", LOGO_SVG.format(s=128), 128)
    write("shelf_icon", LOGO_SVG.format(s=32), 32)
    # 2e icone d'etagere : la toolbox ouverte directement sur Modeling & UV
    write("shelf_modeling", SHELF_CAT_SVG.format(s=32, c=cat_color["modeling"],
                                                  glyph=GLYPHS["cat_modeling"]), 32)
    write("shelf_modeling_128", SHELF_CAT_SVG.format(s=128, c=cat_color["modeling"],
                                                      glyph=GLYPHS["cat_modeling"]), 128)
    print("%d icones generees dans %s" % (len(os.listdir(SVG_OUT)), OUT))


if __name__ == "__main__":
    main()
