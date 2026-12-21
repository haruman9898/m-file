// Neck / lower-side-mechanism centre lines (model units; +Y up, +Z front, origin = under the chin).
// Read off the 4-view sheet (side-view grid overlay: z/y of the pipe centre lines; back view: x of the pipes).
// Right-hand side (x>0) listed; the left side is mirrored (x -> -x). Points run top (y=0.28, under the jaw/head) to bottom (y=-0.20).
// Each pipe is an S-curve in z (back-then-forward), pipes keep >= 0.01 clearance (no crossing).
#pragma once
static const float NECK_Y[5]={0.28f,0.14f,0.00f,-0.10f,-0.20f};
struct NeckPipe{ float x[5]; float z[5]; float r; };
static const NeckPipe NECK_PIPES[3]={
 {{0.090f,0.090f,0.092f,0.095f,0.098f},{-0.07f,-0.09f,-0.07f,-0.045f,-0.02f},0.030f},   // inner (front-most at the base)
 {{0.150f,0.150f,0.153f,0.157f,0.162f},{-0.13f,-0.15f,-0.14f,-0.12f,-0.09f},0.030f},  // middle
 {{0.205f,0.205f,0.208f,0.212f,0.216f},{-0.18f,-0.21f,-0.22f,-0.24f,-0.26f},0.030f}   // outer (rear, flares out)
};
static const float RING_AT[3]={0.25f,0.50f,0.75f};      // ring seams: equal spacing along each pipe
// red cable (one per side), runs from behind the head (y=0.34) to the neck base, inside the outer pipes
static const float RED_Y[6]={0.34f,0.28f,0.14f,0.00f,-0.10f,-0.20f};
static const float RED_X[6]={0.135f,0.135f,0.135f,0.140f,0.145f,0.150f};
static const float RED_Z[6]={-0.30f,-0.22f,-0.22f,-0.20f,-0.17f,-0.15f};
// grey curved arm (flat band swept along a curve in the side plane): (z,y) points, band at x=0.17
static const float ARM_Z[5]={-0.23f,-0.20f,-0.08f,0.05f,0.13f};
static const float ARM_Y[5]={0.335f,0.30f,0.265f,0.235f,0.20f};
