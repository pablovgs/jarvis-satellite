// ============================================================================
// BOÎTIER JARVIS "ECO SNAP-FIT" — ULTRA-LÉGER SANS VIS (~32g de filament)
// ============================================================================
// Inspiré du principe Snap-Fit / Slide-In (type MakerWorld #2238514)
// - Parois optimisées FDM : 1.6 mm (4 périmètres de 0.4 mm, 0% infill perdu)
// - Zéro vis / Zéro insert : Fermeture par 4 clips élastiques + rails PCB
// - Cotes officielles constructeurs :
//   * ESP32-S3 44-pin : 67.0 x 31.0 x 8.5 mm (rails sans vis)
//   * MAX98357A       : 19.4 x 17.8 mm
//   * CJMCU-INA219    : 25.6 x 22.3 mm
//   * INMP441         : Ø 14.2 mm (trou central Ø 1.5 mm)
//   * HP B-40         : Ø 40.4 mm x 18.0 mm (chambre acoustique isolée)
//   * Bouton 16 mm    : Ø 16.2 mm (écrou 19 mm sur plats)
// ============================================================================

render_mode = 0; // [0:Complete, 1:Base_SnapFit, 2:Top_SnapFit, 3:Exploded]
$fn = 60;

/* [1. Enveloppe Ultra-Compacte Économique (mm)] */
box_w       = 74.0;   // Largeur réduite au strict minimum (31 + 26 + marges)
box_d       = 74.0;   // Profondeur réduite au strict minimum (67 + parois)
box_h_rear  = 42.0;   // Hauteur arrière abaissée (-22% de matière)
box_h_front = 18.0;   // Hauteur avant fine
wall        = 1.6;    // 4 lignes de buse 0.4mm = impression rapide, légère et nerveuse
corner_r    = 5.0;
split_z     = 13.0;   // Plan de joint bas

/* [2. Dimensions Constructeurs Exactes] */
esp_l       = 67.2;
esp_w       = 31.2;
esp_pin_h   = 8.8;    // Hauteur libre sous PCB pour les 44 broches

usbc_w      = 12.4;
usbc_h      = 6.8;

amp_l       = 19.6;   // MAX98357A (19.4 + 0.2 jeu)
amp_w       = 18.0;   // (17.8 + 0.2 jeu)

ina_l       = 25.8;   // INA219 (25.6 + 0.2 jeu)
ina_w       = 22.5;   // (22.3 + 0.2 jeu)

spk_d       = 40.4;   // HP B-40
spk_ring_h  = 16.5;   // Jupe acoustique allégée

btn_d       = 16.2;   // Bouton M16
mic_d       = 14.3;   // INMP441 (14.1 + 0.2 jeu)

slope_angle = atan2(box_h_rear - box_h_front, box_d);
function roof_z_at(y) = box_h_front + ((y + box_d/2) / box_d) * (box_h_rear - box_h_front);

// Positions internes optimisées
esp_x = -box_w/2 + wall + 2.0 + esp_w/2;
esp_y = 0;

spk_x = 12.5;
spk_y = -2.0;
spk_z = roof_z_at(spk_y);

btn_x = -19.0;
btn_y = 14.0;
btn_z = roof_z_at(btn_y);

mic_x = -19.0;
mic_y = -18.0;
mic_z = roof_z_at(mic_y);

// ============================================================================
// GÉOMÉTRIE DE BASE
// ============================================================================
module rounded_rect_2d(w, d, r) {
    offset(r = r) offset(delta = -r) square([w, d], center = true);
}

module eco_hull(shrink = 0) {
    w = box_w - 2 * shrink;
    d = box_d - 2 * shrink;
    r = max(0.6, corner_r - shrink);
    roof_shift = shrink / cos(slope_angle);

    intersection() {
        translate([0, 0, shrink])
        linear_extrude(height = box_h_rear + 5)
            rounded_rect_2d(w, d, r);

        translate([0, -box_d/2, box_h_front - roof_shift])
        rotate([slope_angle, 0, 0])
        translate([0, box_d/2, -100])
            cube([box_w * 2, box_d * 3, 200], center = true);
    }
}

// ============================================================================
// PIÈCE 1 : SOCLE ULTRA-LÉGER "SLIDE & SNAP" (SANS VIS)
// ============================================================================
module eco_base() {
    difference() {
        union() {
            // Coque basse de Z=0 à split_z
            intersection() {
                eco_hull(0);
                translate([0, 0, split_z/2])
                    cube([box_w + 4, box_d + 4, split_z], center = true);
            }
            // 4 Languettes Snap-Fit élastiques sur les parois gauche et droite
            for (sx = [-1, 1], sy = [-18, 18]) {
                translate([sx * (box_w/2 - wall - 0.6), sy, split_z]) {
                    // Lame verticale flexible
                    translate([0, 0, 1.2])
                        cube([1.2, 8.0, 4.2], center = true);
                    // Ergots de clipsage biseautés vers l'extérieur
                    translate([sx * 0.4, 0, 2.6])
                    rotate([90, 0, 0])
                        cylinder(d = 1.4, h = 8.0, center = true, $fn = 16);
                }
            }
        }

        // Évidement interne (fond de 1.6 mm)
        translate([0, 0, wall])
        linear_extrude(height = split_z + 10)
            rounded_rect_2d(box_w - 2*wall, box_d - 2*wall, max(0.8, corner_r - wall));

        // Grille d'allègement & ventilation sous le socle (économise ~4g de plastique)
        for (vy = [-22 : 6.5 : 22]) {
            translate([0, vy, -0.5]) {
                hull() {
                    translate([-box_w/2 + 12, 0, 0]) cylinder(d = 3.2, h = wall + 1);
                    translate([ box_w/2 - 12, 0, 0]) cylinder(d = 3.2, h = wall + 1);
                }
            }
        }

        // Ouverture arrière USB-C "COM"
        translate([esp_x, box_d/2 - wall/2, wall + esp_pin_h])
            cube([usbc_w, wall * 4, usbc_h], center = true);
    }

    // --- RAILS DE CLIPSAGE ÉCORCHÉS (SANS MATIÈRE PLEINE INUTILE) ---

    // 1. 4 Clips d'angle minimalistes pour l'ESP32-S3 (comme MakerWorld #2238514)
    for (end_y = [-esp_l/2 + 6, esp_l/2 - 6]) {
        translate([esp_x, esp_y + end_y, wall]) {
            difference() {
                union() {
                    translate([-(esp_w/2 + 0.8), 0, (esp_pin_h + 1.8)/2])
                        cube([2.0, 9.0, esp_pin_h + 1.8], center = true);
                    translate([ (esp_w/2 + 0.8), 0, (esp_pin_h + 1.8)/2])
                        cube([2.0, 9.0, esp_pin_h + 1.8], center = true);
                }
                // Gorge recevant le bord du PCB à Z = esp_pin_h
                translate([0, 0, esp_pin_h + 1.2])
                    cube([esp_w + 0.3, 12.0, 2.4], center = true);
            }
        }
    }

    // 2. Berceau minimaliste par plots de coin pour MAX98357A (avant-droit)
    amp_x = box_w/2 - wall - amp_w/2 - 3.5;
    amp_y = -box_d/2 + wall + amp_l/2 + 6.0;
    translate([amp_x, amp_y, wall]) {
        difference() {
            cube([amp_w + 2.4, amp_l + 2.4, 3.6], center = true);
            translate([0, 0, 0.8]) cube([amp_w, amp_l, 3.6], center = true);
            cube([amp_w - 2.0, amp_l - 2.0, 5.0], center = true);
        }
    }

    // 3. Berceau minimaliste pour INA219 (arrière-droit)
    ina_x = box_w/2 - wall - ina_w/2 - 3.5;
    ina_y = box_d/2 - wall - ina_l/2 - 6.0;
    translate([ina_x, ina_y, wall]) {
        difference() {
            cube([ina_w + 2.4, ina_l + 2.4, 3.6], center = true);
            translate([0, 0, 0.8]) cube([ina_w, ina_l, 3.6], center = true);
            cube([ina_w - 2.0, ina_l - 2.0, 5.0], center = true);
        }
    }
}

// ============================================================================
// PIÈCE 2 : COQUE SUPÉRIEURE "ECO SNAP-FIT" (PAROI 1.6 MM)
// ============================================================================
module eco_top() {
    difference() {
        union() {
            // Coque supérieure fine de 1.6 mm
            difference() {
                intersection() {
                    eco_hull(0);
                    translate([0, 0, split_z + 40])
                        cube([box_w + 4, box_d + 4, 80], center = true);
                }
                eco_hull(wall);
                translate([0, 0, split_z - 2])
                    linear_extrude(height = 4)
                    rounded_rect_2d(box_w - 2*wall, box_d - 2*wall, max(0.8, corner_r - wall));
            }

            // Jupe acoustique fine (paroi 1.4 mm) autour du haut-parleur B-40
            intersection() {
                eco_hull(0.2);
                translate([spk_x, spk_y, spk_z])
                rotate([slope_angle, 0, 0])
                translate([0, 0, -spk_ring_h])
                    cylinder(d = spk_d + 2.8, h = spk_ring_h);
            }

            // Bague fine de maintien du microphone INMP441 (Ø 14.3 mm)
            intersection() {
                eco_hull(0.2);
                translate([mic_x, mic_y, mic_z])
                rotate([slope_angle, 0, 0])
                translate([0, 0, -4.5])
                    cylinder(d = mic_d + 2.6, h = 4.5);
            }
        }

        // 1. Rainures internes recevant les 4 clips Snap-Fit du socle
        for (sx = [-1, 1], sy = [-18, 18]) {
            translate([sx * (box_w/2 - wall + 0.1), sy, split_z + 2.6])
            rotate([90, 0, 0])
                cylinder(d = 1.6, h = 9.0, center = true, $fn = 16);
        }

        // 2. Grille nid d'abeille haute transparence + logement HP B-40
        translate([spk_x, spk_y, spk_z])
        rotate([slope_angle, 0, 0]) {
            // Grille nid d'abeille
            hex_r = 2.4;
            step_x = hex_r * 1.82;
            step_y = hex_r * sqrt(3) * 1.06;
            intersection() {
                cylinder(d = spk_d - 2.5, h = 10, center = true);
                union() {
                    for (r = [-6:6], c = [-6:6]) {
                        hx = c * step_x;
                        hy = r * step_y + ((abs(c) % 2 == 1) ? step_y/2 : 0);
                        if (sqrt(hx*hx + hy*hy) < (spk_d/2 - 2.0)) {
                            translate([hx, hy, 0]) rotate([0, 0, 30])
                                cylinder(r = hex_r * 0.84, h = 12, center = true, $fn = 6);
                        }
                    }
                }
            }
            // Alésage interne Ø 40.4 mm
            translate([0, 0, -spk_ring_h - wall])
                cylinder(d = spk_d, h = spk_ring_h);
        }

        // 3. Perçage Bouton 16 mm (paroi déjà à 1.6 mm -> aucun lamage lourd requis !)
        translate([btn_x, btn_y, btn_z])
        rotate([slope_angle, 0, 0])
            cylinder(d = btn_d, h = 12, center = true);

        // 4. Orifice Microphone INMP441 (Ø 1.8 mm) + clipsage disque Ø 14.3 mm
        translate([mic_x, mic_y, mic_z])
        rotate([slope_angle, 0, 0]) {
            cylinder(d = 1.8, h = 10, center = true);
            translate([0, 0, -wall - 3.5])
                cylinder(d = mic_d, h = 3.6);
        }

        // 5. Découpe arrière USB-C
        translate([esp_x, box_d/2 - wall/2, wall + esp_pin_h])
            cube([usbc_w, wall * 4, usbc_h], center = true);
    }
}

// ============================================================================
// SÉLECTION DU RENDU
// ============================================================================
if (render_mode == 1) {
    eco_base();
} else if (render_mode == 2) {
    eco_top();
} else if (render_mode == 3) {
    color("Teal") eco_base();
    translate([0, 0, 26]) color("WhiteSmoke") eco_top();
} else {
    color("Teal") eco_base();
    color("WhiteSmoke") eco_top();
}
