---
source_commit: "0312a89d33e1affe698d389d67cb9af1b4d12569"
source_sha256: "b4cea229c5490f334532fb7eda83f35afbedeb9ae1b704f48092537b3c25264a"
---

# vLLM에 오신 것을 환영합니다

[최신 영어 원문](https://github.com/vllm-project/vllm/blob/main/docs/README.md) | [번역 기준 원문](https://github.com/vllm-project/vllm/blob/0312a89d33e1affe698d389d67cb9af1b4d12569/docs/README.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logos/vllm-logo-text-dark.png">
    <img src="assets/logos/vllm-logo-text-light.png" alt="vLLM" width="60%">
  </picture>
</p>

**누구나 쉽고 빠르게, 적은 비용으로 LLM을 서빙할 수 있습니다.**

[GitHub에서 vLLM 보기](https://github.com/vllm-project/vllm) | [알림 구독](https://github.com/vllm-project/vllm/subscription) | [포크](https://github.com/vllm-project/vllm/fork)

vLLM은 대규모 언어 모델(LLM)의 추론(inference)과 서빙(serving)을 위한 빠르고 사용하기 쉬운 라이브러리입니다.

vLLM은 UC 버클리의 [Sky Computing Lab](https://sky.cs.berkeley.edu)에서 처음 개발되었으며, 가장 활발한 오픈 소스 AI 프로젝트 중 하나로 성장했습니다. 지금은 수십 곳의 학술 기관과 기업을 아우르는 커뮤니티에서 2,000명이 넘는 기여자가 개발과 유지보수에 참여하고 있습니다.

vLLM으로 무엇을 하고 싶은지에 따라 다음 문서부터 읽어 보세요.

- vLLM에서 오픈 소스 모델을 실행하려면 [빠른 시작 가이드](https://github.com/vllm-project/vllm/blob/main/docs/getting_started/quickstart.md)를 읽어 보세요.
- vLLM으로 애플리케이션을 개발하려면 [사용자 가이드](https://github.com/vllm-project/vllm/blob/main/docs/usage/README.md)를 읽어 보세요.
- vLLM 자체를 개발하려면 [개발자 가이드](https://github.com/vllm-project/vllm/blob/main/docs/contributing/README.md)를 읽어 보세요.

vLLM의 개발 계획과 릴리스 내역은 다음에서 확인할 수 있습니다.

- [로드맵](https://roadmap.vllm.ai)
- [릴리스](https://github.com/vllm-project/vllm/releases)

vLLM의 성능상 특징은 다음과 같습니다.

- 최고 수준의 서빙 처리량(throughput)
- [**PagedAttention**](https://blog.vllm.ai/2023/06/20/vllm.html)을 활용한 어텐션의 키와 값(KV)을 저장하는 메모리의 효율적인 관리
- 들어오는 요청의 연속 배칭(continuous batching), 청크 단위 프리필(chunked prefill), 접두사 캐싱(prefix caching)
- CUDA/HIP 그래프를 모델의 일부 구간 또는 전체에 적용해 빠르고 유연하게 모델을 실행
- FP8, MXFP8/MXFP4, NVFP4, INT8, INT4, GPTQ/AWQ, GGUF, compressed-tensors, ModelOpt, TorchAO 등 [다양한 양자화 형식과 도구](https://docs.vllm.ai/en/latest/features/quantization/index.html) 지원
- FlashAttention, FlashInfer, TRTLLM-GEN, FlashMLA, Triton 등 최적화된 어텐션 커널
- CUTLASS, TRTLLM-GEN, CuTeDSL을 활용해 다양한 수치 정밀도에 최적화한 GEMM/MoE 커널
- n-gram, suffix, EAGLE, DFlash 등 다양한 추측 디코딩(speculative decoding) 기법
- `torch.compile`을 활용한 자동 커널 생성과 그래프 수준 변환
- 프리필(prefill), 디코딩(decode), 인코딩(encode) 단계의 분리 실행

vLLM은 다양한 모델과 실행 환경에서 쉽게 사용할 수 있도록 다음 기능을 제공합니다.

- 널리 쓰이는 Hugging Face 모델과의 손쉬운 통합
- *병렬 샘플링(parallel sampling)*, *빔 탐색(beam search)* 등 다양한 디코딩 알고리즘을 이용한 고처리량 서빙
- 분산 추론을 위한 텐서, 파이프라인, 데이터, 전문가(expert), 컨텍스트 병렬 처리
- 생성 결과 스트리밍
- xgrammar 또는 guidance를 이용한 구조화된 출력 생성
- 도구 호출(tool calling)과 추론 과정(reasoning)을 읽어 내는 파서
- OpenAI 호환 API 서버와 Anthropic Messages API 및 gRPC 지원
- 밀집(dense) 계층과 전문가 혼합(MoE) 계층에서 여러 LoRA 어댑터를 효율적으로 사용
- NVIDIA와 AMD의 GPU를 지원하며 x86, ARM, PowerPC CPU도 지원합니다. 하드웨어 플러그인을 통해 Google TPU, Intel Gaudi, IBM Spyre, Huawei Ascend, Rebellions NPU, Apple Silicon, MetaX GPU, Iluvatar CoreX GPU 등도 지원합니다.

vLLM은 Hugging Face에 공개된 200개 이상의 모델 아키텍처를 지원합니다. 대표적인 예는 다음과 같습니다.

- 디코더 전용 LLM(Llama, Qwen, Gemma 등)
- 전문가 혼합(MoE) LLM(Mixtral, DeepSeek-V3, Qwen-MoE, GPT-OSS 등)
- 하이브리드 어텐션 및 상태 공간 모델(Mamba, Qwen3.5 등)
- 멀티모달 모델(LLaVA, Qwen-VL, Pixtral 등)
- 임베딩 및 검색 모델(E5-Mistral, GTE, ColBERT 등)
- 보상 모델과 분류 모델(Qwen-Math 등)

[지원 모델 전체 목록](https://github.com/vllm-project/vllm/blob/main/docs/models/supported_models.md)에서 모델별 지원 여부를 확인할 수 있습니다.

vLLM을 더 자세히 알아보려면 다음 자료를 참고하세요.

- [vLLM을 처음 공개한 블로그 글](https://blog.vllm.ai/2023/06/20/vllm.html)에서 PagedAttention을 소개합니다.
- [vLLM 논문](https://arxiv.org/abs/2309.06180) (SOSP 2023)
- Cade Daniel 외, [연속 배칭으로 LLM 추론 처리량을 23배로 높이면서 p50 지연 시간을 줄이는 방법](https://www.anyscale.com/blog/continuous-batching-llm-inference)
- [vLLM 밋업](https://github.com/vllm-project/vllm/blob/main/docs/community/meetups.md)
