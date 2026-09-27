#!/usr/bin/env python3
"""
QUANTUM EVOLVED RANDOM FOREST
Pure Python - NO PICKLE FILES

This is a RandomForest converted to pure Python if/else statements.
Every decision is transparent and readable by humans and judges!

Evolution Stats:
- Elite Trees: 22
- Evolution Stages: 1
- Avg Coherence: 0.9315
- Avg Generation: 4.0
"""

import numpy as np


# Elite Tree #0
# Blake Hash: 2e686bec5adec47c8b29a1dd786de171
# Coherence: 0.937992
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_000(x):
    """Elite Tree - Blake: 2e686bec..., Coherence: 0.9380"""
    if x[76] <= -0.002502:
        if x[70] <= -0.002899:
            if x[7] <= -0.003367:
                return 1.895089
            else:
                return 2.122656
        else:
            if x[71] <= -0.011779:
                return 1.171765
            else:
                return 1.723899
    else:
        if x[29] <= 0.001425:
            if x[109] <= 0.000411:
                return 1.553243
            else:
                return 1.600905
        else:
            if x[57] <= 0.000016:
                return 1.185783
            else:
                return 1.513770


# Elite Tree #1
# Blake Hash: 79b8bd155b7198747cdea97872c3fb7f
# Coherence: 0.936912
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_001(x):
    """Elite Tree - Blake: 79b8bd15..., Coherence: 0.9369"""
    if x[48] <= 0.020419:
        if x[93] <= 0.007764:
            if x[113] <= 0.014622:
                return 1.554097
            else:
                return 1.763121
        else:
            if x[93] <= 0.035396:
                return 1.257112
            else:
                return 1.506370
    else:
        if x[122] <= 0.000024:
            if x[86] <= -0.000013:
                return 1.628304
            else:
                return 1.290904
        else:
            if x[43] <= -0.000004:
                return 1.436015
            else:
                return 1.766680


# Elite Tree #2
# Blake Hash: f779ff910938e50f5ad4db9893fad03b
# Coherence: 0.936275
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_002(x):
    """Elite Tree - Blake: f779ff91..., Coherence: 0.9363"""
    if x[16] <= 0.017092:
        if x[16] <= -0.061098:
            if x[47] <= 0.000518:
                return 2.266350
            else:
                return 1.636852
        else:
            if x[0] <= 0.000510:
                return 1.554275
            else:
                return 1.491193
    else:
        if x[0] <= -0.000013:
            if x[39] <= 0.000003:
                return 2.384069
            else:
                return 1.824896
        else:
            if x[14] <= -0.000034:
                return 2.372210
            else:
                return 1.738850


# Elite Tree #3
# Blake Hash: 4b4ddb9b427d85b5accba93254b845ca
# Coherence: 0.934882
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_003(x):
    """Elite Tree - Blake: 4b4ddb9b..., Coherence: 0.9349"""
    if x[120] <= 0.022983:
        if x[105] <= -0.002932:
            if x[113] <= -0.010830:
                return 1.486508
            else:
                return 1.790116
        else:
            if x[26] <= 0.001199:
                return 1.553736
            else:
                return 1.514099
    else:
        if x[10] <= -0.000022:
            if x[61] <= 0.000000:
                return 2.291183
            else:
                return 1.975978
        else:
            if x[32] <= 0.000047:
                return 1.687541
            else:
                return 2.269435


# Elite Tree #4
# Blake Hash: 8c428b3bf571581e03e5d88027d503b7
# Coherence: 0.934359
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_004(x):
    """Elite Tree - Blake: 8c428b3b..., Coherence: 0.9344"""
    if x[124] <= -0.011210:
        if x[124] <= -0.119999:
            if x[124] <= -0.204027:
                return 1.099173
            else:
                return 1.473175
        else:
            if x[72] <= -0.000024:
                return 1.706711
            else:
                return 1.979055
    else:
        if x[13] <= -0.002852:
            if x[124] <= -0.009856:
                return 1.110211
            else:
                return 1.798690
        else:
            if x[98] <= -0.003209:
                return 1.441331
            else:
                return 1.554060


# Elite Tree #5
# Blake Hash: 997805b8737d11aec4824c89becf2b37
# Coherence: 0.933538
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_005(x):
    """Elite Tree - Blake: 997805b8..., Coherence: 0.9335"""
    if x[0] <= 0.000529:
        if x[16] <= 0.017257:
            if x[31] <= 0.006209:
                return 1.554771
            else:
                return 0.619913
        else:
            if x[31] <= -0.000023:
                return 2.355242
            else:
                return 1.806295
    else:
        if x[60] <= 0.000078:
            if x[87] <= -0.000128:
                return 1.755475
            else:
                return 1.329776
        else:
            if x[7] <= 0.000000:
                return 1.728671
            else:
                return 1.525925


# Elite Tree #6
# Blake Hash: 56d437e318fd310b4724801140f03464
# Coherence: 0.933388
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_006(x):
    """Elite Tree - Blake: 56d437e3..., Coherence: 0.9334"""
    if x[12] <= 0.000284:
        if x[7] <= -0.003326:
            if x[21] <= 0.000518:
                return 1.623091
            else:
                return 0.813449
        else:
            if x[106] <= -0.006446:
                return 1.728932
            else:
                return 1.553367
    else:
        if x[116] <= 0.000024:
            if x[99] <= -0.000181:
                return 1.112962
            else:
                return 1.377093
        else:
            if x[118] <= 0.001084:
                return 1.603517
            else:
                return 1.521018


# Elite Tree #7
# Blake Hash: 8cc6c8de13c81296b1d605a80b38da3b
# Coherence: 0.932878
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_007(x):
    """Elite Tree - Blake: 8cc6c8de..., Coherence: 0.9329"""
    if x[120] <= 0.015339:
        if x[21] <= -0.002871:
            if x[98] <= -0.000103:
                return 1.991605
            else:
                return 1.440705
        else:
            if x[106] <= -0.006445:
                return 1.722780
            else:
                return 1.552786
    else:
        if x[119] <= -0.000032:
            if x[4] <= -0.000018:
                return 2.347243
            else:
                return 1.872987
        else:
            if x[78] <= 0.000025:
                return 1.677543
            else:
                return 2.446917


# Elite Tree #8
# Blake Hash: a46c096b6b9955fb05f84f571a7b61be
# Coherence: 0.932747
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_008(x):
    """Elite Tree - Blake: a46c096b..., Coherence: 0.9327"""
    if x[120] <= 0.015319:
        if x[48] <= 0.005068:
            if x[33] <= -0.000262:
                return 1.524077
            else:
                return 1.554843
        else:
            if x[21] <= -0.000679:
                return 0.137019
            else:
                return 1.449541
    else:
        if x[60] <= -0.000051:
            if x[40] <= -0.000047:
                return 2.326877
            else:
                return 2.647941
        else:
            if x[19] <= -0.000024:
                return 2.032103
            else:
                return 1.720822


# Elite Tree #9
# Blake Hash: a7a3b4e0ce770569e0e2aeabd7f22015
# Coherence: 0.932302
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_009(x):
    """Elite Tree - Blake: a7a3b4e0..., Coherence: 0.9323"""
    if x[53] <= -0.002904:
        if x[124] <= -0.009869:
            if x[103] <= -0.017905:
                return 1.722233
            else:
                return 1.135624
        else:
            if x[66] <= 0.000170:
                return 1.731623
            else:
                return 2.200426
    else:
        if x[1] <= 0.000249:
            if x[120] <= 0.022983:
                return 1.553832
            else:
                return 1.774076
        else:
            if x[46] <= 0.000264:
                return 1.433257
            else:
                return 1.560183


# Elite Tree #10
# Blake Hash: bccc3c4bdb223537006023b589924b1d
# Coherence: 0.932093
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_010(x):
    """Elite Tree - Blake: bccc3c4b..., Coherence: 0.9321"""
    if x[113] <= 0.013971:
        if x[24] <= -0.002803:
            if x[28] <= 0.000007:
                return 1.936119
            else:
                return 1.614667
        else:
            if x[67] <= 0.002206:
                return 1.553469
            else:
                return 1.454464
    else:
        if x[16] <= 0.000170:
            if x[38] <= 0.000064:
                return 1.790986
            else:
                return 2.645934
        else:
            if x[105] <= 0.000011:
                return 0.789570
            else:
                return 1.838036


# Elite Tree #11
# Blake Hash: 3c50567a7b61d267c2e5cdbb97fac21c
# Coherence: 0.931345
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_011(x):
    """Elite Tree - Blake: 3c50567a..., Coherence: 0.9313"""
    if x[42] <= -0.002512:
        if x[77] <= 0.000072:
            if x[28] <= -0.002867:
                return 1.988091
            else:
                return 1.700575
        else:
            if x[37] <= -0.001291:
                return 0.828683
            else:
                return 1.658691
    else:
        if x[9] <= 0.001112:
            if x[104] <= 0.000401:
                return 1.553445
            else:
                return 1.629925
        else:
            if x[118] <= -0.000311:
                return 0.999808
            else:
                return 1.508729


# Elite Tree #12
# Blake Hash: 8945f33ad46a81448d05a24bade8e008
# Coherence: 0.929839
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_012(x):
    """Elite Tree - Blake: 8945f33a..., Coherence: 0.9298"""
    if x[29] <= 0.001425:
        if x[119] <= 0.019310:
            if x[0] <= 0.000259:
                return 1.554689
            else:
                return 1.494464
        else:
            if x[20] <= 0.027323:
                return 1.753781
            else:
                return 2.593750
    else:
        if x[46] <= 0.000354:
            if x[126] <= -0.000708:
                return 2.032670
            else:
                return 1.251682
        else:
            if x[94] <= 0.000921:
                return 1.652348
            else:
                return 1.508306


# Elite Tree #13
# Blake Hash: 71180298d4663fcf19e48f2e246f50e1
# Coherence: 0.929606
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_013(x):
    """Elite Tree - Blake: 71180298..., Coherence: 0.9296"""
    if x[54] <= -0.002853:
        if x[18] <= -0.007291:
            if x[112] <= 0.000104:
                return 1.078082
            else:
                return 1.694106
        else:
            if x[80] <= 0.000566:
                return 1.796143
            else:
                return 2.228653
    else:
        if x[17] <= 0.001150:
            if x[93] <= 0.007440:
                return 1.554343
            else:
                return 1.335766
        else:
            if x[48] <= 0.000746:
                return 1.365867
            else:
                return 1.528744


# Elite Tree #14
# Blake Hash: 893efe4be5d664382a94e2441a82ecb4
# Coherence: 0.929077
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_014(x):
    """Elite Tree - Blake: 893efe4b..., Coherence: 0.9291"""
    if x[67] <= 0.002203:
        if x[93] <= 0.008401:
            if x[10] <= 0.079683:
                return 1.554405
            else:
                return 0.007812
        else:
            if x[87] <= -0.000043:
                return 0.857789
            else:
                return 1.306631
    else:
        if x[50] <= -0.000013:
            if x[111] <= 0.000026:
                return 1.377548
            else:
                return 0.628483
        else:
            if x[40] <= 0.015266:
                return 1.505013
            else:
                return 1.836732


# Elite Tree #15
# Blake Hash: db2c984710eab8f37c06ff1a9fceb3e1
# Coherence: 0.928926
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_015(x):
    """Elite Tree - Blake: db2c9847..., Coherence: 0.9289"""
    if x[120] <= 0.015143:
        if x[0] <= 0.000295:
            if x[12] <= 0.000347:
                return 1.555428
            else:
                return 1.352781
        else:
            if x[120] <= 0.000047:
                return 1.372087
            else:
                return 1.544622
    else:
        if x[105] <= 0.000009:
            if x[114] <= 0.000079:
                return 1.718887
            else:
                return 0.424711
        else:
            if x[125] <= 0.000050:
                return 2.422927
            else:
                return 1.833117


# Elite Tree #16
# Blake Hash: bca35b44df10804eeb37b873776c83b2
# Coherence: 0.928470
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_016(x):
    """Elite Tree - Blake: bca35b44..., Coherence: 0.9285"""
    if x[80] <= -0.002721:
        if x[83] <= -0.007133:
            if x[27] <= -0.019477:
                return 1.907659
            else:
                return 1.584207
        else:
            if x[30] <= 0.000184:
                return 1.849101
            else:
                return 1.186298
    else:
        if x[93] <= 0.007157:
            if x[26] <= -0.001961:
                return 1.484372
            else:
                return 1.554272
        else:
            if x[74] <= 0.014788:
                return 1.330959
            else:
                return 1.892018


# Elite Tree #17
# Blake Hash: 160e0f234b3bf067f8e46cb1f2c74d4f
# Coherence: 0.928242
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_017(x):
    """Elite Tree - Blake: 160e0f23..., Coherence: 0.9282"""
    if x[37] <= -0.001872:
        if x[94] <= -0.000589:
            if x[109] <= -0.002897:
                return 1.729855
            else:
                return 1.490054
        else:
            if x[113] <= 0.000727:
                return 1.299165
            else:
                return 0.723185
    else:
        if x[76] <= -0.000259:
            if x[6] <= -0.000641:
                return 1.565705
            else:
                return 1.643247
        else:
            if x[37] <= -0.000279:
                return 1.456391
            else:
                return 1.554298


# Elite Tree #18
# Blake Hash: 86322935927a9664b57f674147053950
# Coherence: 0.928140
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_018(x):
    """Elite Tree - Blake: 86322935..., Coherence: 0.9281"""
    if x[78] <= -0.002853:
        if x[98] <= -0.002799:
            if x[48] <= -0.002374:
                return 2.004278
            else:
                return 1.460938
        else:
            if x[113] <= 0.000546:
                return 1.269231
            else:
                return 2.279948
    else:
        if x[124] <= -0.011093:
            if x[26] <= -0.000017:
                return 1.349175
            else:
                return 1.819272
        else:
            if x[37] <= -0.001868:
                return 1.475560
            else:
                return 1.553944


# Elite Tree #19
# Blake Hash: 4eae2a7025e024b2fa9253e29699027e
# Coherence: 0.927677
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_019(x):
    """Elite Tree - Blake: 4eae2a70..., Coherence: 0.9277"""
    if x[66] <= 0.000277:
        if x[66] <= -0.000284:
            if x[52] <= -0.000336:
                return 1.481644
            else:
                return 1.626916
        else:
            if x[40] <= -0.000424:
                return 1.760694
            else:
                return 1.547812
    else:
        if x[35] <= 0.000785:
            if x[18] <= -0.000057:
                return 1.403174
            else:
                return 1.631307
        else:
            if x[40] <= 0.002975:
                return 1.480515
            else:
                return 1.976621


# Elite Tree #20
# Blake Hash: f8c4a9d0496259fa011cea0c32b11767
# Coherence: 0.927555
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_020(x):
    """Elite Tree - Blake: f8c4a9d0..., Coherence: 0.9276"""
    if x[66] <= 0.000275:
        if x[0] <= 0.002218:
            if x[51] <= 0.000682:
                return 1.551362
            else:
                return 1.728325
        else:
            if x[42] <= 0.000018:
                return 1.345494
            else:
                return 1.505992
    else:
        if x[54] <= 0.000807:
            if x[26] <= -0.000063:
                return 1.433746
            else:
                return 1.630146
        else:
            if x[12] <= 0.001659:
                return 1.432249
            else:
                return 1.499403


# Elite Tree #21
# Blake Hash: f275585dfda46790df533bb53f03aded
# Coherence: 0.926972
# Generation: 4
# Mutations: 2
# Survival Stages: [2, 3, 4, 5]
def elite_tree_021(x):
    """Elite Tree - Blake: f275585d..., Coherence: 0.9270"""
    if x[12] <= 0.000285:
        if x[48] <= 0.017381:
            if x[16] <= 0.016538:
                return 1.554245
            else:
                return 1.965363
        else:
            if x[105] <= -0.000011:
                return 1.706261
            else:
                return 1.337355
    else:
        if x[114] <= 0.000024:
            if x[36] <= 0.000295:
                return 1.325488
            else:
                return 1.572016
        else:
            if x[105] <= 0.001153:
                return 1.596877
            else:
                return 1.516747


def predict(eeg_sample):
    """
    Ensemble prediction from 22 evolved elite trees
    
    Args:
        eeg_sample: EEG data (features used for training)
    Returns:
        Prediction (float)
    """
    predictions = [
        elite_tree_000(eeg_sample),
        elite_tree_001(eeg_sample),
        elite_tree_002(eeg_sample),
        elite_tree_003(eeg_sample),
        elite_tree_004(eeg_sample),
        elite_tree_005(eeg_sample),
        elite_tree_006(eeg_sample),
        elite_tree_007(eeg_sample),
        elite_tree_008(eeg_sample),
        elite_tree_009(eeg_sample),
        elite_tree_010(eeg_sample),
        elite_tree_011(eeg_sample),
        elite_tree_012(eeg_sample),
        elite_tree_013(eeg_sample),
        elite_tree_014(eeg_sample),
        elite_tree_015(eeg_sample),
        elite_tree_016(eeg_sample),
        elite_tree_017(eeg_sample),
        elite_tree_018(eeg_sample),
        elite_tree_019(eeg_sample),
        elite_tree_020(eeg_sample),
        elite_tree_021(eeg_sample),
    ]
    return np.mean(predictions)


class EvolvedQuantumForest:
    """Wrapper class for sklearn-like API"""
    
    def predict(self, X):
        """Predict on multiple samples"""
        if X.ndim == 1:
            return predict(X)
        else:
            return np.array([predict(x) for x in X])
