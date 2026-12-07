# Benchmark CPU de eficiencia IA

Alcance: toy de recuperación asociativa. No es una comparación de LLM entrenados.

| Algoritmo | T | MSE | ms | Parámetros de proyección | Memoria activación | Complejidad |
|---|---:|---:|---:|---:|---:|---|
| dense_attention | 128 | 0.000000 | 0.0084 | 4096 | 16384 | O(T^2 d) |
| linear_attention | 128 | 0.000200 | 0.0388 | 4096 | 4096 | O(T d^2) |
| sparse_attention_k8 | 128 | 0.047928 | 0.0132 | 4096 | 1024 | O(T d + T k) |
| diagonal_ssm | 128 | 0.037230 | 0.2694 | 96 | 4128 | O(T d) |
| dense_attention | 256 | 0.000000 | 0.0099 | 4096 | 65536 | O(T^2 d) |
| linear_attention | 256 | 0.000070 | 0.0497 | 4096 | 8192 | O(T d^2) |
| sparse_attention_k8 | 256 | 0.108526 | 0.0144 | 4096 | 2048 | O(T d + T k) |
| diagonal_ssm | 256 | 0.032566 | 0.5080 | 96 | 8224 | O(T d) |
| dense_attention | 512 | 0.000000 | 0.0136 | 4096 | 262144 | O(T^2 d) |
| linear_attention | 512 | 0.000039 | 0.2826 | 4096 | 16384 | O(T d^2) |
| sparse_attention_k8 | 512 | 0.127139 | 0.0168 | 4096 | 4096 | O(T d + T k) |
| diagonal_ssm | 512 | 0.034605 | 1.0093 | 96 | 16416 | O(T d) |
| dense_attention | 1024 | 0.000000 | 0.0199 | 4096 | 1048576 | O(T^2 d) |
| linear_attention | 1024 | 0.000021 | 0.5595 | 4096 | 32768 | O(T d^2) |
| sparse_attention_k8 | 1024 | 0.100980 | 0.0200 | 4096 | 8192 | O(T d + T k) |
| diagonal_ssm | 1024 | 0.029880 | 1.9561 | 96 | 32800 | O(T d) |
| dense_attention | 2048 | 0.000000 | 0.0364 | 4096 | 4194304 | O(T^2 d) |
| linear_attention | 2048 | 0.000012 | 1.1233 | 4096 | 65536 | O(T d^2) |
| sparse_attention_k8 | 2048 | 0.140694 | 0.0256 | 4096 | 16384 | O(T d + T k) |
| diagonal_ssm | 2048 | 0.031758 | 4.0592 | 96 | 65568 | O(T d) |

Frontera de Pareto: dense_attention@128, linear_attention@128, sparse_attention_k8@128, dense_attention@256, linear_attention@256, sparse_attention_k8@256, dense_attention@512, linear_attention@512, sparse_attention_k8@512, dense_attention@1024, linear_attention@1024, sparse_attention_k8@1024, dense_attention@2048, linear_attention@2048, sparse_attention_k8@2048
