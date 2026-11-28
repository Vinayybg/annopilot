# Model comparison on the 'test' split (896 objects)

| Model | mAP@[.5:.95] (95% interval) | AP50 | AP75 |
|---|---|---|---|
| small | 0.299 (0.271 to 0.344) | 0.392 | 0.320 |
| large | 0.342 (0.315 to 0.385) | 0.445 | 0.358 |

Paired difference small minus large: -0.042 (95% interval -0.064 to -0.019), significant. Intervals come from 200 resamples of whole images.

| Class | AP small | AP large |
|---|---|---|
| bag_wrapper | 0.321 | 0.377 |
| bottle | 0.544 | 0.602 |
| can_metal | 0.433 | 0.453 |
| cap_lid | 0.258 | 0.359 |
| carton_paper | 0.379 | 0.340 |
| cigarette | 0.092 | 0.136 |
| cup_container | 0.424 | 0.518 |
| other | 0.045 | 0.047 |
| plastic_misc | 0.197 | 0.241 |
