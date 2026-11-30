//Maya ASCII 2022 scene
//Name: Glass_FacadeJitter.ma
//Codeset: UTF-8
requires maya "2022";
requires -nodeType "aiColorCorrect" -nodeType "aiColorJitter" -nodeType "aiMultiply"
		 -nodeType "aiRange" -nodeType "aiStandardSurface" "mtoa" "5.3.5.1";
currentUnit -l centimeter -a degree -t film;
fileInfo "application" "maya";
fileInfo "product" "Maya 2022";
fileInfo "version" "2022";
fileInfo "cutIdentifier" "202404181309-e755672e54";
createNode aiStandardSurface -n "Glass_SH";
	rename -uid "FEE6EE00-001B-D2AF-6AB3-BFCD0000046A";
	setAttr ".thin_walled" yes;
createNode aiRange -n "aiRange8";
	rename -uid "0D96AE00-0006-6444-6AC6-5EA90000ECE6";
	setAttr ".input_min" 0.20499999821186066;
	setAttr ".output_max" 0.98159509897232056;
createNode aiColorCorrect -n "aiColorCorrect4";
	rename -uid "FEE6EE00-001B-D2AF-6AB3-BFCD0000046E";
	setAttr ".saturation" 0.56000000238418579;
createNode shadingEngine -n "Glass_SG";
	rename -uid "FEE6EE00-001B-D2AF-6AB3-BFCD00000468";
	addAttr -ci true -h true -sn "aal" -ln "attributeAliasList" -dt "attributeAlias";
	setAttr ".ihi" 0;
	setAttr ".ro" yes;
	setAttr -s 5 ".aovs";
	setAttr ".aovs[0].aov_name" -type "string" "P";
	setAttr ".aovs[1].aov_name" -type "string" "Z";
	setAttr ".aovs[2].aov_name" -type "string" "diffuse_direct";
	setAttr ".aovs[3].aov_name" -type "string" "RGBA_spotlight";
	setAttr ".aovs[4].aov_name" -type "string" "SP";
	setAttr ".aal" -type "attributeAlias" {"ai_aov_spotlight","aiCustomAOVs[0]","ai_aov_Z"
		,"aiCustomAOVs[1]"} ;
createNode aiColorJitter -n "aiColorJitter1";
	rename -uid "FEE6EE00-001B-D2AF-6AB3-C00400000479";
	addAttr -ci true -sn "typeSwitch" -ln "typeSwitch" -min 0 -max 3 -en "User Data:Procedural:Object:Face" 
		-at "enum";
	setAttr ".obj_gain_min" -0.012500000186264515;
	setAttr ".obj_gain_max" 0.014999999664723873;
	setAttr ".obj_hue_min" -0.019999999552965164;
	setAttr ".obj_hue_max" -0.034013606607913971;
	setAttr ".obj_saturation_min" -0.44999998807907104;
	setAttr ".obj_saturation_max" -0.15000000596046448;
	setAttr ".obj_seed" 464;
	setAttr ".face_mode" 1;
	setAttr ".typeSwitch" 2;
createNode aiMultiply -n "aiMultiply8";
	rename -uid "0D96AE00-0006-6444-6AC6-5E830000ECE5";
createNode aiRange -n "aiRange9";
	rename -uid "0D96AE00-0006-6444-6AC6-61ED0000ED75";
	setAttr ".input_min" 0.10000000149011612;
createNode file -n "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4";
	rename -uid "FEE6EE00-001B-D2AF-6AB3-BFCD0000046F";
	setAttr ".ftn" -type "string" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty.jpg";
	setAttr ".cs" -type "string" "srgb_texture";
	setAttr ".ifr" yes;
createNode aiRange -n "aiRange3";
	rename -uid "FEE6EE00-001B-D2AF-6AB3-CD3600000B71";
	setAttr ".output_max" 0.5;
	setAttr ".smoothstep" yes;
createNode file -n "file9";
	rename -uid "0D96AE00-0006-6444-6AC6-5E660000ECE3";
	setAttr ".ftn" -type "string" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_transmission2.jpg";
	setAttr ".cs" -type "string" "raw";
	setAttr ".ifr" yes;
createNode file -n "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1";
	rename -uid "FEE6EE00-001B-D2AF-6AB3-CD2200000B6F";
	setAttr ".ftn" -type "string" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2.jpg";
	setAttr ".cs" -type "string" "raw";
createNode place2dTexture -n "place2dTexture26";
	rename -uid "0D96AE00-0006-6444-6AC6-5E660000ECE4";
createNode place2dTexture -n "place2dTexture12";
	rename -uid "FEE6EE00-001B-D2AF-6AB3-BFCD00000470";
createNode place2dTexture -n "place2dTexture9";
	rename -uid "FEE6EE00-001B-D2AF-6AB3-CD2200000B70";
createNode materialInfo -n "materialInfo4";
	rename -uid "FEE6EE00-001B-D2AF-6AB3-BFCD00000469";
connectAttr "aiRange9.outr" "Glass_SH.specular_roughness"
		;
connectAttr "aiColorCorrect4.out" "Glass_SH.base_color"
		;
connectAttr "aiRange8.outr" "Glass_SH.transmission";
connectAttr "aiMultiply8.out" "aiRange8.input";
connectAttr "aiColorJitter1.out" "aiColorCorrect4.input"
		;
connectAttr "Glass_SH.out" "Glass_SG.ss";
connectAttr "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.oc" "aiColorJitter1.input"
		;
connectAttr "aiRange3.out" "aiMultiply8.input1"
		;
connectAttr "file9.oc" "aiMultiply8.input2";
connectAttr "aiMultiply8.out" "aiRange9.input";
connectAttr ":defaultColorMgtGlobals.cme" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.cme"
		;
connectAttr ":defaultColorMgtGlobals.cfe" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.cmcf"
		;
connectAttr ":defaultColorMgtGlobals.cfp" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.cmcp"
		;
connectAttr ":defaultColorMgtGlobals.wsn" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.ws"
		;
connectAttr "place2dTexture12.c" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.c"
		;
connectAttr "place2dTexture12.tf" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.tf"
		;
connectAttr "place2dTexture12.rf" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.rf"
		;
connectAttr "place2dTexture12.mu" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.mu"
		;
connectAttr "place2dTexture12.mv" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.mv"
		;
connectAttr "place2dTexture12.s" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.s"
		;
connectAttr "place2dTexture12.wu" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.wu"
		;
connectAttr "place2dTexture12.wv" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.wv"
		;
connectAttr "place2dTexture12.re" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.re"
		;
connectAttr "place2dTexture12.of" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.of"
		;
connectAttr "place2dTexture12.r" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.ro"
		;
connectAttr "place2dTexture12.n" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.n"
		;
connectAttr "place2dTexture12.vt1" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.vt1"
		;
connectAttr "place2dTexture12.vt2" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.vt2"
		;
connectAttr "place2dTexture12.vt3" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.vt3"
		;
connectAttr "place2dTexture12.vc1" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.vc1"
		;
connectAttr "place2dTexture12.o" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.uv"
		;
connectAttr "place2dTexture12.ofs" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.fs"
		;
connectAttr "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.oc" "aiRange3.input"
		;
connectAttr ":defaultColorMgtGlobals.cme" "file9.cme";
connectAttr ":defaultColorMgtGlobals.cfe" "file9.cmcf";
connectAttr ":defaultColorMgtGlobals.cfp" "file9.cmcp";
connectAttr ":defaultColorMgtGlobals.wsn" "file9.ws";
connectAttr "place2dTexture26.c" "file9.c";
connectAttr "place2dTexture26.tf" "file9.tf";
connectAttr "place2dTexture26.rf" "file9.rf";
connectAttr "place2dTexture26.mu" "file9.mu";
connectAttr "place2dTexture26.mv" "file9.mv";
connectAttr "place2dTexture26.s" "file9.s";
connectAttr "place2dTexture26.wu" "file9.wu";
connectAttr "place2dTexture26.wv" "file9.wv";
connectAttr "place2dTexture26.re" "file9.re";
connectAttr "place2dTexture26.of" "file9.of";
connectAttr "place2dTexture26.r" "file9.ro";
connectAttr "place2dTexture26.n" "file9.n";
connectAttr "place2dTexture26.vt1" "file9.vt1";
connectAttr "place2dTexture26.vt2" "file9.vt2";
connectAttr "place2dTexture26.vt3" "file9.vt3";
connectAttr "place2dTexture26.vc1" "file9.vc1";
connectAttr "place2dTexture26.o" "file9.uv";
connectAttr "place2dTexture26.ofs" "file9.fs";
connectAttr ":defaultColorMgtGlobals.cme" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.cme"
		;
connectAttr ":defaultColorMgtGlobals.cfe" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.cmcf"
		;
connectAttr ":defaultColorMgtGlobals.cfp" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.cmcp"
		;
connectAttr ":defaultColorMgtGlobals.wsn" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.ws"
		;
connectAttr "place2dTexture9.c" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.c"
		;
connectAttr "place2dTexture9.tf" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.tf"
		;
connectAttr "place2dTexture9.rf" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.rf"
		;
connectAttr "place2dTexture9.mu" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.mu"
		;
connectAttr "place2dTexture9.mv" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.mv"
		;
connectAttr "place2dTexture9.s" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.s"
		;
connectAttr "place2dTexture9.wu" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.wu"
		;
connectAttr "place2dTexture9.wv" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.wv"
		;
connectAttr "place2dTexture9.re" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.re"
		;
connectAttr "place2dTexture9.of" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.of"
		;
connectAttr "place2dTexture9.r" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.ro"
		;
connectAttr "place2dTexture9.n" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.n"
		;
connectAttr "place2dTexture9.vt1" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.vt1"
		;
connectAttr "place2dTexture9.vt2" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.vt2"
		;
connectAttr "place2dTexture9.vt3" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.vt3"
		;
connectAttr "place2dTexture9.vc1" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.vc1"
		;
connectAttr "place2dTexture9.o" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.uv"
		;
connectAttr "place2dTexture9.ofs" "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.fs"
		;
connectAttr "Glass_SG.msg" "materialInfo4.sg"
		;
connectAttr "Glass_SH.msg" "materialInfo4.m"
		;
connectAttr "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.msg" "materialInfo4.t"
		 -na;
relationship "link" ":lightLinker1" "Glass_SG.message" ":defaultLightSet.message";
relationship "shadowLink" ":lightLinker1" "Glass_SG.message" ":defaultLightSet.message";
connectAttr "Glass_SG.pa" ":renderPartition.st" -na;
connectAttr "Glass_SH.msg" ":defaultShaderList1.s" -na;
connectAttr "aiColorCorrect4.msg" ":defaultRenderUtilityList1.u"
		 -na;
connectAttr "place2dTexture12.msg" ":defaultRenderUtilityList1.u"
		 -na;
connectAttr "aiColorJitter1.msg" ":defaultRenderUtilityList1.u"
		 -na;
connectAttr "place2dTexture9.msg" ":defaultRenderUtilityList1.u"
		 -na;
connectAttr "aiRange3.msg" ":defaultRenderUtilityList1.u"
		 -na;
connectAttr "place2dTexture26.msg" ":defaultRenderUtilityList1.u" -na;
connectAttr "aiMultiply8.msg" ":defaultRenderUtilityList1.u" -na;
connectAttr "aiRange8.msg" ":defaultRenderUtilityList1.u" -na;
connectAttr "aiRange9.msg" ":defaultRenderUtilityList1.u" -na;
connectAttr "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_4.msg" ":defaultTextureList1.tx"
		 -na;
connectAttr "TCom_BuildingsIndustrial0088_3_XL_NoIpWarranty_opacity2_1.msg" ":defaultTextureList1.tx"
		 -na;
connectAttr "file9.msg" ":defaultTextureList1.tx" -na;
// End of Glass_FacadeJitter.ma
