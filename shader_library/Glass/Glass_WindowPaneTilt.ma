//Maya ASCII 2022 scene
//Name: Glass_WindowPaneTilt.ma
//Codeset: ANSI_X3.4-1968
requires maya "2022";
requires -nodeType "colorConstant" -nodeType "floatMath" "lookdevKit" "1.0";
requires -nodeType "aiStandardSurface" -nodeType "aiNormalMap" -nodeType "aiColorCorrect"
		 -nodeType "aiColorJitter" "mtoa" "5.3.5.1";
currentUnit -l centimeter -a degree -t film;
fileInfo "application" "maya";
fileInfo "product" "Maya 2022";
fileInfo "version" "2022";
fileInfo "cutIdentifier" "202404181309-e755672e54";
createNode floatMath -n "floatMath2";
	rename -uid "CC621DC0-0000-205D-6A26-907900000DFD";
createNode aiColorJitter -n "pasted__aiColorJitter2";
	rename -uid "CC621DC0-0000-205D-6A26-901A00000DF7";
	addAttr -ci true -sn "typeSwitch" -ln "typeSwitch" -min 0 -max 3 -en "User Data:Procedural:Object:Face" 
		-at "enum";
	setAttr ".face_gain_min" -1;
	setAttr ".face_gain_max" 1;
	setAttr ".face_seed" 2;
	setAttr ".face_mode" 1;
	setAttr ".typeSwitch" 3;
createNode colorConstant -n "colorConstant1";
	rename -uid "CC621DC0-0000-205D-6A26-8FA800000DF4";
	setAttr "._c" -type "float3" 0.25119999 0.2246 0.8976 ;
createNode floatMath -n "floatMath1";
	rename -uid "CC621DC0-0000-205D-6A26-907000000DFC";
createNode aiColorCorrect -n "aiColorCorrect5";
	rename -uid "CC621DC0-0000-205D-6A26-90F600000DFF";
createNode aiNormalMap -n "aiNormalMap2";
	rename -uid "CC621DC0-0000-205D-6A26-90D100000DFE";
	setAttr ".strength" 0.014999999664723873;
createNode aiColorJitter -n "aiColorJitter2";
	rename -uid "CC621DC0-0000-205D-6A26-8F3700000DF3";
	addAttr -ci true -sn "typeSwitch" -ln "typeSwitch" -min 0 -max 3 -en "User Data:Procedural:Object:Face" 
		-at "enum";
	setAttr ".face_gain_min" -1;
	setAttr ".face_gain_max" 1;
	setAttr ".face_mode" 1;
	setAttr ".typeSwitch" 3;
createNode aiStandardSurface -n "Window_glass";
	rename -uid "25F72DC0-0000-603F-6A23-004D00001031";
	setAttr ".base_color" -type "float3" 1 1 1 ;
	setAttr ".specular_roughness" 0.059999998658895493;
	setAttr ".metalness" 0.72027969360351562;
createNode shadingEngine -n "aiStandardSurface1SG";
	rename -uid "25F72DC0-0000-603F-6A23-004D00001032";
	addAttr -ci true -h true -sn "aal" -ln "attributeAliasList" -dt "attributeAlias";
	setAttr ".ihi" 0;
	setAttr ".ro" yes;
	setAttr -s 17 ".aovs";
	setAttr ".aovs[0].aov_name" -type "string" "ID";
	setAttr ".aovs[1].aov_name" -type "string" "N";
	setAttr ".aovs[2].aov_name" -type "string" "P";
	setAttr ".aovs[3].aov_name" -type "string" "Pref";
	setAttr ".aovs[4].aov_name" -type "string" "Z";
	setAttr ".aovs[5].aov_name" -type "string" "coat";
	setAttr ".aovs[6].aov_name" -type "string" "denoise_albedo";
	setAttr ".aovs[7].aov_name" -type "string" "diffuse";
	setAttr ".aovs[8].aov_name" -type "string" "diffuse_direct";
	setAttr ".aovs[9].aov_name" -type "string" "diffuse_indirect";
	setAttr ".aovs[10].aov_name" -type "string" "direct";
	setAttr ".aovs[11].aov_name" -type "string" "indirect";
	setAttr ".aovs[12].aov_name" -type "string" "motionvector";
	setAttr ".aovs[13].aov_name" -type "string" "specular";
	setAttr ".aovs[14].aov_name" -type "string" "specular_direct";
	setAttr ".aovs[15].aov_name" -type "string" "specular_indirect";
	setAttr ".aovs[16].aov_name" -type "string" "SUN_spec";
	setAttr ".aal" -type "attributeAlias" {"ai_aov_ID","aiCustomAOVs[0]","ai_aov_direct"
		,"aiCustomAOVs[10]","ai_aov_indirect","aiCustomAOVs[11]","ai_aov_motionvector","aiCustomAOVs[12]"
		,"ai_aov_specular","aiCustomAOVs[13]","ai_aov_specular_direct","aiCustomAOVs[14]"
		,"ai_aov_specular_indirect","aiCustomAOVs[15]","ai_aov_SUN_spec","aiCustomAOVs[16]"
		,"ai_aov_N","aiCustomAOVs[1]","ai_aov_P","aiCustomAOVs[2]","ai_aov_Pref","aiCustomAOVs[3]"
		,"ai_aov_Z","aiCustomAOVs[4]","ai_aov_coat","aiCustomAOVs[5]","ai_aov_denoise_albedo"
		,"aiCustomAOVs[6]","ai_aov_diffuse","aiCustomAOVs[7]","ai_aov_diffuse_direct","aiCustomAOVs[8]"
		,"ai_aov_diffuse_indirect","aiCustomAOVs[9]"} ;
createNode materialInfo -n "materialInfo13";
	rename -uid "25F72DC0-0000-603F-6A23-004D00001033";
connectAttr "colorConstant1.ocg" "floatMath2._fa";
connectAttr "pasted__aiColorJitter2.outr" "floatMath2._fb";
connectAttr "colorConstant1.ocr" "floatMath1._fa";
connectAttr "aiColorJitter2.outr" "floatMath1._fb";
connectAttr "floatMath1.of" "aiColorCorrect5.inputr";
connectAttr "colorConstant1.ocb" "aiColorCorrect5.inputb";
connectAttr "floatMath2.of" "aiColorCorrect5.inputg";
connectAttr "aiColorCorrect5.out" "aiNormalMap2.input";
connectAttr "aiNormalMap2.out" "Window_glass.n";
connectAttr "Window_glass.out" "aiStandardSurface1SG.ss";
connectAttr "aiStandardSurface1SG.msg" "materialInfo13.sg";
connectAttr "Window_glass.msg" "materialInfo13.m";
connectAttr "Window_glass.msg" "materialInfo13.t" -na;
relationship "link" ":lightLinker1" "aiStandardSurface1SG.message" ":defaultLightSet.message";
relationship "shadowLink" ":lightLinker1" "aiStandardSurface1SG.message" ":defaultLightSet.message";
connectAttr "aiStandardSurface1SG.pa" ":renderPartition.st" -na;
connectAttr "Window_glass.msg" ":defaultShaderList1.s" -na;
connectAttr "aiColorJitter2.msg" ":defaultRenderUtilityList1.u" -na;
connectAttr "colorConstant1.msg" ":defaultRenderUtilityList1.u" -na;
connectAttr "pasted__aiColorJitter2.msg" ":defaultRenderUtilityList1.u" -na;
connectAttr "floatMath1.msg" ":defaultRenderUtilityList1.u" -na;
connectAttr "floatMath2.msg" ":defaultRenderUtilityList1.u" -na;
connectAttr "aiNormalMap2.msg" ":defaultRenderUtilityList1.u" -na;
connectAttr "aiColorCorrect5.msg" ":defaultRenderUtilityList1.u" -na;
// End of Glass_WindowPaneTilt.ma
