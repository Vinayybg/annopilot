# AP per class on the TACO test split (mAP@[.5:.95])

| Class | Test objects | RF-DETR Small | RF-DETR Large | OWLv2 (zero-shot) |
|---|---|---|---|---|
| bottle | 78 | 0.544 | 0.602 | 0.486 |
| cup_container | 57 | 0.424 | 0.518 | 0.261 |
| can_metal | 79 | 0.433 | 0.453 | 0.239 |
| bag_wrapper | 162 | 0.321 | 0.377 | 0.187 |
| cap_lid | 74 | 0.258 | 0.359 | 0.121 |
| carton_paper | 94 | 0.379 | 0.340 | 0.156 |
| plastic_misc | 131 | 0.197 | 0.241 | 0.028 |
| cigarette | 101 | 0.092 | 0.136 | 0.058 |
| other | 120 | 0.045 | 0.047 | 0.000 |

Overall: Small 0.299, Large 0.342, OWLv2 0.171 (896 objects).

Every class has at least 57 test objects, but per-class AP is still noisy: no intervals are computed per class.
