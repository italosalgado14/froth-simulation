# Objetive
This document describes the exact expected simulation behavior objective. The idea is that the simulation in this project should be as similar as possible to the following description.

# Flotation Cells - The context:
Flotation cells are fundamental equipment in mineral processing, used to separate valuable particles from gangue through a physicochemical process.
Physical Description
The cells are tanks, typically rectangular or cylindrical, built from steel with internal linings resistant to abrasion and corrosion. Inside, a rotor (impeller) agitates the pulp and disperses air.
The cell contents have very distinctive visual characteristics:

The pulp (a mixture of water, ground ore, and reagents) looks turbid and dense, with colors varying by mineral: dark gray to black for lead or copper sulfides, greenish for oxidized copper minerals, or reddish-brown for iron ores.
The surface froth is the most characteristic zone. It forms a layer of mineral-laden bubbles at the top. Its color depends on the concentrate: dark metallic tones for copper sulfides (chalcopyrite), shiny gray for lead (galena), or golden yellow for pyrite. The texture is dense, viscous, and "loaded" bubbles — almost creamy in appearance, very different from ordinary soap foam.
The bubbles vary in size (typically 0.5–2 mm), and when mineralized they appear opaque and heavy, with metallic reflections on their surface.

The process relies on differences in surface hydrophobicity between minerals:

Ground ore is mixed with water to form a pulp, and reagents are added: collectors (make target particles hydrophobic), frothers (stabilize bubbles), and modifiers (adjust pH and selectivity).
The impeller agitates the pulp and injects air, generating fine bubbles.
Hydrophobic particles attach to the bubbles and rise to the surface, forming the mineralized froth.
This froth overflows or is removed by scrapers as concentrate.
Hydrophilic particles (gangue) remain in the pulp and exit as tailings.

It's essentially a selective separation process where surface chemistry does all the work, exploiting the air-water-solid interface.

### Real examples
Real example are in example_real_froth folder. You found .png reference images and .avi videos of the real dynamics in a real flotation cell, only if you need them.

# About the expected simulation:

The goal is to implement a simulation in Blender that generates a realistic simulation to help train a deep model in another project (here we will only generate the simulation and the dataset). Therefore, it is important that a bubble segmentation mask is generated as a result, to train image segmentation models.

## General Description of the necessary Flotation Cell Simulation
The simulation showing the interface between two zones of a flotation cell:
Right Side — Flotation Cell (Pulp Zone)
The right portion of the simulation is covered with a dense layer of mineralized bubbles (froth). These bubbles vary significantly in size: there are large, rounded bubbles mixed with many smaller ones that fill the gaps between them. The bubble surfaces appear smooth and reflective, with a wet, metallic sheen typical of froth carrying mineral particles. The froth layer looks thick and tightly packed, sitting at a higher elevation than the channel on the left — this is the top of the pulp/froth bed inside the cell.
Left Side — Launder (Canaleta)
On the left side there is a collection launder (canaleta). It sits at a lower elevation than the froth surface on the right. You can see the transition zone where the surface drops off — there is a visible lip or weir edge running roughly vertically in the image, separating the cell from the launder. The launder surface appears darker, wetter, and with less froth, suggesting the froth has already collapsed partially or drained into it.

## Elevation and Flow Description (for 3D Modeling)
Here's how the geometry and flow work, which should help for a Blender simulation:

### Elevation profile (cross-section, from right to left):

The highest point is the froth surface on the right (inside the cell). This is a convex, irregular bubbly surface.
Moving left, the froth reaches the weir lip — a sharp vertical or near-vertical edge (the cell wall). This is the overflow point.
The froth spills over this lip and falls into the launder, which sits noticeably lower.
The launder floor is the lowest point visible in the image.

### Flow dynamics:

The froth moves horizontally from right to left across the cell surface, pushed by rising air bubbles from below.
At the weir, it overflows and cascades downward into the launder — a gravitational, laminar-to-turbulent fall.
In the launder, the collapsed froth (now a liquid slurry) flows along the channel toward a discharge point (not visible).

## Key modeling notes for Blender:

The froth is not flat — model it as an irregular bumpy surface with varying sphere sizes packed together.
The weir lip creates a sharp elevation drop — this is where you'd place a fluid emission or particle transition in a simulation.
The launder has a slight slope along its length for drainage.
The bubble layer has a somewhat dome-like profile near the weir, as froth piles up before spilling over.
Lighting in the real image comes from above-right, giving the bubbles strong specular highlights — useful reference for material/shader setup.

## Ilumination and camera

The camera perspective and the ilumination usually is fixed for simulation (we need to see constant ilumniation and camera to only evaluate the simulation).
When all the pipeline is tests and finished we make datasets in batch of 100: every 100 generated images, we make a variarion of ilumnation and camera position.
But this generation must be throught an external script (bash) calling the python script.
