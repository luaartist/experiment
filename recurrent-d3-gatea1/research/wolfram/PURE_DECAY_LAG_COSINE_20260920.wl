Clear[p, x0, m, i];

ass =
  Element[{p, x0}, Reals] &&
  0 < p < 1 &&
  x0 != 0 &&
  Element[m, Integers] &&
  m >= 2;

muX = Sum[p^i * x0, {i, 0, m - 1}] / m;
muY = Sum[p^(i + 1) * x0, {i, 0, m - 1}] / m;

num = Sum[
  (p^i * x0 - muX) * (p^(i + 1) * x0 - muY),
  {i, 0, m - 1}
];

denX2 = Sum[(p^i * x0 - muX)^2, {i, 0, m - 1}];
denY2 = Sum[(p^(i + 1) * x0 - muY)^2, {i, 0, m - 1}];

Print["muY == p*muX:            ", FullSimplify[muY == p * muX, ass]];
Print["num == p*denX2:          ", FullSimplify[num == p * denX2, ass]];
Print["denY2 == p^2*denX2:      ", FullSimplify[denY2 == p^2 * denX2, ass]];
Print["denX2 > 0:               ", FullSimplify[denX2 > 0, ass]];
Print["lagCosine == 1:          ", FullSimplify[num/(Sqrt[denX2] * Sqrt[denY2]) == 1, ass]];

Print["\n--- Spot check: p=0.92, x0=1, m=44 ---"];
spotP = 0.92;
spotX0 = 1;
spotM = 44;
spotNum = Sum[(spotP^i * spotX0 - (Sum[spotP^j * spotX0, {j, 0, spotM - 1}] / spotM)) *
  (spotP^(i + 1) * spotX0 - (Sum[spotP^(j + 1) * spotX0, {j, 0, spotM - 1}] / spotM)),
  {i, 0, spotM - 1}];
spotDenX2 = Sum[(spotP^i * spotX0 - (Sum[spotP^j * spotX0, {j, 0, spotM - 1}] / spotM))^2,
  {i, 0, spotM - 1}];
spotDenY2 = Sum[(spotP^(i + 1) * spotX0 - (Sum[spotP^(j + 1) * spotX0, {j, 0, spotM - 1}] / spotM))^2,
  {i, 0, spotM - 1}];
Print["lagCosine at spot: ", spotNum / (Sqrt[spotDenX2] * Sqrt[spotDenY2])];