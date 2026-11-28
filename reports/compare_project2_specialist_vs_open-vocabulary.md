# Model comparison on the 'test' split (896 objects)

| Model | mAP@[.5:.95] (95% interval) | AP50 | AP75 |
|---|---|---|---|
| specialist | 0.299 (0.271 to 0.344) | 0.392 | 0.320 |
| open-vocabulary | 0.171 (0.153 to 0.204) | 0.240 | 0.178 |

Paired difference specialist minus open-vocabulary: +0.128 (95% interval +0.098 to +0.164), significant. Intervals come from 200 resamples of whole images.

| Class | AP specialist | AP open-vocabulary |
|---|---|---|
| bag_wrapper | 0.321 | 0.187 |
| bottle | 0.544 | 0.486 |
| can_metal | 0.433 | 0.239 |
| cap_lid | 0.258 | 0.121 |
| carton_paper | 0.379 | 0.156 |
| cigarette | 0.092 | 0.058 |
| cup_container | 0.424 | 0.261 |
| other | 0.045 | 0.000 |
| plastic_misc | 0.197 | 0.028 |
