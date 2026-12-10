# -*- coding: utf-8 -*-
"""DynFrame workbench registration (GUI).

IMPORTANT: FreeCAD exec's this file with separate globals/locals, so
module-level names (imports, variables) are NOT visible inside the class
body or its methods. Therefore:
  * the class body uses only literal attributes (no module variables);
  * every method imports what it needs locally;
  * the icon path is computed inside __init__ (local imports, no __file__).
Breaking these rules makes the workbench fail to register at startup with
errors like "name '_ICON' is not defined" — even though it works when the
file is exec'd by hand in a single namespace.
"""

import FreeCAD
import FreeCADGui


class DynFrameWorkbench(FreeCADGui.Workbench):
    MenuText = "DynFrame"
    ToolTip = "Inventor-style Frame Generator, modeling helpers and export tools"

    def __init__(self):
        import os
        try:
            import FreeCAD
            icon = os.path.join(FreeCAD.getUserAppDataDir(),
                                "Mod", "DynFrame", "icons", "dynframe.svg")
            if os.path.exists(icon):
                self.__class__.Icon = icon
        except Exception:
            pass

    def Initialize(self):
        import FreeCAD
        try:
            import dynframe_commands  # noqa: F401  (registers DynFrame_* commands)
        except Exception:
            import traceback
            FreeCAD.Console.PrintError("DynFrame: commands failed to load\n"
                                       + traceback.format_exc())
            return

        frame = ["DynFrame_InsertFrame", "DynFrame_CustomSection",
                 "DynFrame_InsertEndCap", "DynFrame_CornerJoint",
                 "DynFrame_FrameMemberInfo",
                 "DynFrame_InsertMembers",
                 "DynFrame_RebuildFromSketch",
                 "DynFrame_ChangeProfile", "DynFrame_LengthenShorten",
                 "DynFrame_ExtendToFace", "DynFrame_TrimButt", "DynFrame_Miter",
                 "DynFrame_TrimToFace"]
        pattern = ["DynFrame_MirrorMembers", "DynFrame_RectPattern",
                   "DynFrame_CircPattern"]
        skel = ["DynFrame_Skeleton3D", "DynFrame_ConstrainedSketch"]
        model = ["DynFrame_Hole", "DynFrame_QuickFillet"]
        report = ["DynFrame_CutList", "DynFrame_BOM"]
        panel = ["DynFrame_Manager", "DynFrame_ResultsViewer"]
        structure = ["DynFrame_GridGen", "DynFrame_AddBars",
                     "DynFrame_ArcMembers", "DynFrame_BulkEdit",
                     "DynFrame_BarsFromMembers", "DynFrame_EditTables",
                     "DynFrame_BuildFromTables", "DynFrame_AddPlate"]
        loads = ["DynFrame_NewLoadCase", "DynFrame_DefineSupport",
                 "DynFrame_AddNodalLoad", "DynFrame_AddMemberLoad",
                 "DynFrame_AddPlateLoad", "DynFrame_AddWindLoad",
                 "DynFrame_AddSnowLoad", "DynFrame_AddCladdingLoad",
                 "DynFrame_AddImperfection", "DynFrame_AddSettlement",
                 "DynFrame_MemberReleases", "DynFrame_MemberType",
                 "DynFrame_Combinations"]
        results = ["DynFrame_RunAnalysis", "DynFrame_ModalAnalysis",
                   "DynFrame_BucklingAnalysis", "DynFrame_BucklingLengths",
                   "DynFrame_ResponseSpectrum",
                   "DynFrame_LateralForceEC8", "DynFrame_HarmonicAnalysis",
                   "DynFrame_FootfallAnalysis",
                   "DynFrame_ImportGroundMotion", "DynFrame_GMSpectrum",
                   "DynFrame_TimeHistory", "DynFrame_Envelope",
                   "DynFrame_MovingLoad", "DynFrame_CodeCheck",
                   "DynFrame_OptimiseSectionEC3", "DynFrame_DesignGroupsEC3",
                   "DynFrame_PlateReinfEC2", "DynFrame_PunchingEC2",
                   "DynFrame_RcBeamEC2", "DynFrame_RcColumnEC2",
                   "DynFrame_PadFootingEC2", "DynFrame_CombinedFootingEC2",
                   "DynFrame_TimberEC5", "DynFrame_BasePlateEC3",
                   "DynFrame_EndPlateEC3", "DynFrame_CompositeBeamEC4",
                   "DynFrame_FatigueEC3", "DynFrame_PileGroupEC7",
                   "DynFrame_BoltedConnEC3", "DynFrame_FilletWeldEC3",
                   "DynFrame_MasonryEC6", "DynFrame_WarpingTorsionEC3",
                   "DynFrame_AiscSteel",
                   "DynFrame_AluminiumEC9", "DynFrame_TorsionCheckEC3",
                   "DynFrame_PlasticCollapse", "DynFrame_Pushover",
                   "DynFrame_DeflectionCheck",
                   "DynFrame_WallThermal", "DynFrame_ThermalBridge2D",
                   "DynFrame_FireThermal",
                   "DynFrame_ShowDiagram", "DynFrame_CalcNote",
                   "DynFrame_ClearAnalysis"]
        cfd = ["DynFrame_CfdStudy", "DynFrame_CfdAssignBC",
               "DynFrame_CfdFlowInternal", "DynFrame_CfdGallery",
               "DynFrame_CfdExamples", "DynFrame_CfdDomain",
               "DynFrame_CfdMeshFromCad", "DynFrame_CfdFlow",
               "DynFrame_CfdCase", "DynFrame_CfdView"]
        analysis = panel + structure + loads + results + cfd
        io = ["DynFrame_ExportStep", "DynFrame_ExportStl"]
        setup = ["DynFrame_InventorNav"]

        # The TOOLBARS use dropdown groups, so the bar is about a dozen
        # buttons instead of ninety-nine identical little icons spread over
        # two rows. The commands the work actually starts from - Insert
        # Frame, the manager, Calculate, a CFD study - stay as their own
        # buttons; everything else sits behind the group it belongs to. The
        # MENUS below keep every command listed flat, so nothing is less
        # reachable than it was and the accelerators are untouched.
        # Each bar is one STAGE of the work and is named for it, so a bar you
        # are not using switches off whole. Within a bar the command the stage
        # starts from is its own button; the rest sit behind the dropdown they
        # belong to, which is what keeps this to 21 buttons instead of 99.
        tb_frame = ["DynFrame_InsertFrame",         # draw the frame
                    "DynFrame_GrpSection", "DynFrame_GrpModify",
                    "DynFrame_GrpPattern", "DynFrame_GrpSketch",
                    "DynFrame_GrpFeature", "DynFrame_GrpReport"]
        tb_analysis = ["DynFrame_Manager",          # build it, load it, solve
                       "DynFrame_GrpStructure", "DynFrame_GrpLoads",
                       "DynFrame_RunAnalysis", "DynFrame_GrpDynamics",
                       "DynFrame_GrpResults"]
        tb_design = ["DynFrame_GrpSteel",           # check it to a code
                     "DynFrame_GrpConnections", "DynFrame_GrpConcrete",
                     "DynFrame_GrpOther", "DynFrame_GrpThermal"]
        tb_machine = ["DynFrame_GrpPower", "DynFrame_GrpFasten",
                      "DynFrame_GrpSpring", "DynFrame_ToleranceAnalysis"]
        tb_cfd = ["DynFrame_CfdStudy", "DynFrame_GrpCfd"]
        self.appendToolbar("DynFrame · Frame", tb_frame)
        self.appendToolbar("DynFrame · Analysis", tb_analysis)
        self.appendToolbar("DynFrame · Design", tb_design)
        self.appendToolbar("DynFrame · Machine", tb_machine)
        self.appendToolbar("DynFrame · CFD", tb_cfd)
        self.appendToolbar("DynFrame · View", setup)
        machine = ["DynFrame_SpringCompression", "DynFrame_SpringExtension",
                   "DynFrame_SpringTorsion", "DynFrame_SpringBelleville",
                   "DynFrame_ShaftDesign", "DynFrame_SpurGearPair",
                   "DynFrame_BearingLife", "DynFrame_DiscCam",
                   "DynFrame_VBeltDrive", "DynFrame_KeyDIN6885",
                   "DynFrame_SplineCheck", "DynFrame_InvoluteSpline",
                   "DynFrame_ORingGroove",
                   "DynFrame_BoltPreload", "DynFrame_ClevisPin",
                   "DynFrame_ToleranceAnalysis"]
        self.appendMenu(["DynFrame", "Machine design"], machine)
        self.appendMenu(["DynFrame", "Frame"], frame)
        self.appendMenu(["DynFrame", "Modify"], pattern + skel + model)
        self.appendMenu(["DynFrame", "Analysis (Structure)"], structure)
        self.appendMenu(["DynFrame", "Analysis (Loads)"], loads)
        self.appendMenu(["DynFrame", "Analysis (Results)"], results)
        self.appendMenu(["DynFrame", "CFD (OpenFOAM)"], cfd)
        self.appendMenu("DynFrame", frame + pattern + skel + model + report
                        + analysis + io + setup)
        FreeCAD.Console.PrintMessage("DynFrame workbench loaded\n")

    def Activated(self):
        pass

    def Deactivated(self):
        pass

    def GetClassName(self):
        return "Gui::PythonWorkbench"


FreeCADGui.addWorkbench(DynFrameWorkbench())
