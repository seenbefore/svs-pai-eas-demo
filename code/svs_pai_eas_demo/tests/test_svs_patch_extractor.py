from code.svs_pai_eas_demo.core.svs_patch_extractor import limit_patch_candidates


def test_limit_patch_candidates_keeps_order_and_cap():
    candidates = [(0, 0), (512, 0), (1024, 0), (1536, 0)]
    limited = limit_patch_candidates(candidates, max_patches=2)
    assert limited == [(0, 0), (512, 0)]


def test_limit_patch_candidates_handles_empty_input():
    assert limit_patch_candidates([], max_patches=5) == []
