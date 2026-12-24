#!/usr/bin/env python3
from pathlib import Path
import json
import sys

root = Path(sys.argv[1]).resolve() / "src" / "main"
java = root / "java" / "fr" / "limbbylimb"

def replace(path, old, new, *, required=True):
    text = path.read_text()
    if old not in text:
        if required:
            raise SystemExit(f"Expected code fragment not found: {path}: {old[:90]!r}")
        return
    path.write_text(text.replace(old, new))

# 1.21.11 keeps the render-state classes directly under renderer.state.
for path in java.rglob("*.java"):
    rel = "/" + path.relative_to(java).as_posix()
    if "/mc211/" in rel:
        replace(path, "net.minecraft.client.renderer.state.level.",
                "net.minecraft.client.renderer.state.", required=False)

# The PoseStack API switches to rotate()/rotateDegrees() only in 26.1.
poses = java / "client/render/Poses.java"
replace(poses, "//? if >=1.21.11 {", "//? if >=26.1 {", required=False)

# 1.21.11 still uses the 1.21.x PoseStack methods.
replace(java / "client/grab/mc211/GrabPose.java",
        "poseStack.rotateDegrees(Axis.ZP, frame.tiltRollPitch()[0]);",
        "poseStack.mulPose(Axis.ZP.rotationDegrees(frame.tiltRollPitch()[0]));")
replace(java / "client/grab/mc211/GrabPose.java",
        "poseStack.rotateDegrees(Axis.XP, frame.tiltRollPitch()[1]);",
        "poseStack.mulPose(Axis.XP.rotationDegrees(frame.tiltRollPitch()[1]));")
replace(java / "client/mob/mc211/MobModels.java",
        "poseStack.rotateDegrees(Axis.XP, -90.0F);",
        "poseStack.mulPose(Axis.XP.rotationDegrees(-90.0F));")
replace(java / "mixin/client/mc211/gore/LivingEntityRendererMixin.java",
        "poseStack.rotateDegrees(Axis.ZP, limbbylimb$jolt[0]);",
        "poseStack.mulPose(Axis.ZP.rotationDegrees(limbbylimb$jolt[0]));")
replace(java / "mixin/client/mc211/gore/LivingEntityRendererMixin.java",
        "poseStack.rotateDegrees(Axis.XP, limbbylimb$jolt[1]);",
        "poseStack.mulPose(Axis.XP.rotationDegrees(limbbylimb$jolt[1]));")

# Head-gear UV wrapping used a type introduced after 1.21.11; its optional mixin is disabled below.
grab_pose = java / "client/grab/mc211/GrabPose.java"
replace(grab_pose, "import net.minecraft.client.renderer.texture.UvMapping;\n", "", required=False)
text = grab_pose.read_text()
sig = "    public static void noteHeadGear("
start = text.find(sig)
if start >= 0:
    brace = text.find("{", start)
    depth = 0
    end = None
    for i in range(brace, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end is None:
        raise SystemExit("Could not close GrabPose.noteHeadGear")
    grab_pose.write_text(text[:start] + text[end:])

# The first-person entity body / hands pipeline belongs to 26.1, not 1.21.11.
(java / "client/body/mc211/FirstPersonBody.java").write_text(
    "package fr.limbbylimb.client.body.mc211;\n\n"
    "import net.minecraft.world.entity.Entity;\n"
    "import net.minecraft.world.phys.Vec3;\n\n"
    "/** 1.21.11 compatibility stub; the newer first-person extraction pipeline is 26.1-only. */\n"
    "public final class FirstPersonBody {\n"
    "    private FirstPersonBody() {}\n"
    "    public static Vec3 heldEyes(Entity entity, float partialTick) { return null; }\n"
    "}\n"
)

# Prevent 26.1-only mixin sources from being compiled/loaded on 1.21.11.
dummies = {
    "mixin/client/mc211/body/LevelExtractorMixin.java": "fr.limbbylimb.mixin.client.mc211.body",
    "mixin/client/mc211/body/ModelFeatureRendererMixin.java": "fr.limbbylimb.mixin.client.mc211.body",
    "mixin/client/mc211/gore/ModelFeatureRendererMixin.java": "fr.limbbylimb.mixin.client.mc211.gore",
    "mixin/client/mc211/mob/ModelFeatureRendererMixin.java": "fr.limbbylimb.mixin.client.mc211.mob",
    "mixin/client/mc211/pose/ModelFeatureRendererMixin.java": "fr.limbbylimb.mixin.client.mc211.pose",
    "mixin/client/mc211/pose/FirstPersonHandsMixin.java": "fr.limbbylimb.mixin.client.mc211.pose",
}
for rel, package in dummies.items():
    path = java / rel
    path.write_text(
        f"package {package};\n\n"
        "/** Compatibility placeholder: the 26.1 rendering hook is not available in 1.21.11. */\n"
        f"public abstract class {path.stem} {{}}\n"
    )

# 1.21.11 uses LevelRenderer for extraction and submission.
(java / "mixin/client/mc211/LevelRendererMixin.java").write_text("""package fr.limbbylimb.mixin.client.mc211;

import com.mojang.blaze3d.vertex.PoseStack;
import fr.limbbylimb.client.ClientEvents;
import fr.limbbylimb.client.corpse.Corpses;
import fr.limbbylimb.client.grab.GrabClient;
import net.minecraft.client.Camera;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.renderer.LevelRenderer;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.client.renderer.culling.Frustum;
import net.minecraft.client.renderer.state.LevelRenderState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(LevelRenderer.class)
public abstract class LevelRendererMixin {
    @Inject(method = "extractVisibleEntities", at = @At("HEAD"))
    private void limbbylimb$beginFrame(Camera camera, Frustum frustum, DeltaTracker deltaTracker,
                                      LevelRenderState state, CallbackInfo ci) {
        float partialTick = deltaTracker.getGameTimeDeltaPartialTick(false);
        Corpses.beginFrame(partialTick);
        GrabClient.handOver(partialTick);
    }

    @Inject(method = "submitEntities", at = @At("TAIL"))
    private void limbbylimb$entitiesDone(PoseStack poseStack, LevelRenderState state,
                                         SubmitNodeCollector output, CallbackInfo ci) {
        ClientEvents.onWorldEntitiesSubmitted(output, poseStack);
    }
}
""")

# Keep the mature 1.21.x screen and world-creation implementations.
for src_rel, dst_rel, package in [
    ("client/grab/mc1/LimbWheelScreen.java", "client/grab/mc211/LimbWheelScreen.java",
     "fr.limbbylimb.client.grab.mc211"),
    ("client/dev/mc1/TestWorld.java", "client/dev/mc211/TestWorld.java",
     "fr.limbbylimb.client.dev.mc211"),
]:
    src = java / src_rel
    dst = java / dst_rel
    contents = src.read_text()
    first_line, _, rest = contents.partition("\n")
    dst.write_text(f"package {package};\n{rest}")

# Restore pre-26.1 API paths in shared code where 1.21.11 still uses the older signatures.
dev = java / "client/dev/DevGame.java"
text = dev.read_text()
for marker in [
    "return mc.getSingleplayerServer().publishServer",
    "return mc.gui.screen();",
    "mc.gui.setScreen(screen);",
    "if (mc.gui.hud.isHidden() != hidden) mc.gui.hud.toggle();",
    "Screenshot.grab(mc.gameDirectory, name, mc.gameRenderer.mainRenderTarget(), 1, message -> {});",
]:
    pos = text.find(marker)
    if pos < 0:
        raise SystemExit(f"Missing DevGame marker: {marker}")
    guard = text.rfind("//? if >=1.21.11 {", 0, pos)
    if guard < 0:
        raise SystemExit(f"Missing DevGame version guard: {marker}")
    text = text[:guard] + text[guard:].replace("//? if >=1.21.11 {", "//? if >=26.1 {", 1)
dev.write_text(text)

for rel, marker in [
    ("client/dev/BodySteps.java", "mc.gui.toastManager().clear();"),
    ("client/dev/VillagerSteps.java", "player.interactOn(villager, InteractionHand.MAIN_HAND, Vec3.ZERO);"),
    ("client/blow/Blows.java", "player.swing(InteractionHand.MAIN_HAND, player.getMainHandItem().getAttackAnimation(), false);"),
    ("server/Blows.java", "player.swing(net.minecraft.world.InteractionHand.MAIN_HAND, player.getMainHandItem().getAttackAnimation(), false);"),
    ("server/GolemRide.java", "climber.syncVelocity = true;"),
]:
    path = java / rel
    text = path.read_text()
    pos = text.find(marker)
    if pos < 0:
        raise SystemExit(f"Missing source marker: {rel}: {marker}")
    guard = text.rfind("//? if >=1.21.11 {", 0, pos)
    if guard < 0:
        raise SystemExit(f"Missing version guard in {rel}")
    text = text[:guard] + text[guard:].replace("//? if >=1.21.11 {", "//? if >=26.1 {", 1)
    path.write_text(text)

# No scoreText field exists on the 1.21.11 LivingEntityRenderState.
corpse_states = java / "client/corpse/mc211/CorpseStates.java"
replace(corpse_states, "        state.scoreText = null;\n", "", required=False)

# Register only hooks supported by the 1.21.11 rendering API.
config = root / "resources/limbbylimb-mc211.mixins.json"
data = json.loads(config.read_text())
disabled = {
    "client.mc211.body.LevelExtractorMixin",
    "client.mc211.body.ModelFeatureRendererMixin",
    "client.mc211.pose.FirstPersonHandsMixin",
    "client.mc211.pose.ModelFeatureRendererMixin",
    "client.mc211.gore.ModelFeatureRendererMixin",
    "client.mc211.mob.ModelFeatureRendererMixin",
}
data["client"] = [name for name in data["client"] if name not in disabled]
config.write_text(json.dumps(data, indent=2) + "\n")

print("Applied Minecraft 1.21.11 compatibility fixes.")
