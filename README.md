# guillotine-lab

Lab exact (Fraction, thư viện chuẩn thuần) về **xếp container kiểu
guillotine và ALNS** (Adaptive Large Neighborhood Search): optimum
guillotine so với optimum tự do, ràng buộc thực tế (hướng đặt, đỡ,
dễ vỡ, trọng lượng, cân bằng tải, ưu tiên), penalty tăng dần cho
nghiệm không khả thi, và ALNS đồ chơi với toán tử phá/sửa cùng trọng
số thích ứng exact.

> **English summary.** Exact-arithmetic toy inspired only by the
> abstract of arXiv:2612.39109 (learning-guided ALNS for guillotine
> container loading). The pinwheel instance (four 3x2 + one 1x1 in
> 5x5) tiles perfectly for free packing (25/25) but guillotine packing
> reaches only 19/25, yet on seeded random censuses the guillotine gap
> is usually 0 (mean 7/100 to 13/40) — the restriction is catastrophic
> in the worst case and nearly free typically. Rotation is worth
> 59/40 (5x5) to 7/4 (6x6) area on average. Full support costs nothing
> in the census (rearrangement absorbs it), exact load balance with
> random heavy weights costs 34.75 -> 33.08, and making half the boxes
> fragile binds in 9/20 instances. Progressive penalties switch the
> penalised optimum at exact rational thresholds (lambda = 9/10, then
> 4) in the crafted instance. A permutation decoder reaches the true
> guillotine optimum on all tested hard instances, ALNS hits the exact
> optimum in 40/40 runs at 40 iterations (greedy mean 30.25 vs optimum
> 34.75), but honest ablations: uniform operator choice beats adaptive
> weights at small budgets on 6x6, while adaptive wins on 8x8, and
> random permutation sampling matches ALNS at equal decode counts at
> this scale — the decoder is doing most of the work. Forcing four
> 2x2 boxes into one 4x4 block drops the optimum 21 -> 16.
> Standard library only.

## Nguồn cảm hứng và giới hạn

Chỉ đọc abstract của arXiv:2612.39109, "Learning-Guided ALNS for
Guillotine Container Loading with Practical Constraints" (Isabel
Pretterhofer, Eranda Çela, Bettina Klinz, Stefan Lendl, David
Pisinger, Paul Tabatabai; nộp 23/12/2026): bài toán Single Container
Loading chọn và xếp trực giao một tập con hộp 3D vào container để tối
đa thể tích, biến thể guillotine kèm ràng buộc đỡ (support), hướng
(orientation), ưu tiên (priority), vị trí (positioning), xếp chồng
(stacking), trọng lượng (weight) và cân bằng tải (load balancing).
Thuật toán là ALNS dựa trên block, biểu diễn cây guillotine, toán tử
phá/sửa chuyên biệt, tạm cho phép nghiệm không khả thi với penalty
tăng dần, và không gian tham số (kể cả pool toán tử kích thước biến
thiên) được hiệu chuẩn bằng học máy kết hợp khám phá ngẫu nhiên với
Bayesian optimization dùng random forest; thực nghiệm 1.000 instance
benchmark thắng các thuật toán guillotine state-of-the-art trên
instance trung bình và dị thể cao.

Lab này **không** tái lập thuật toán/instance/số đo gốc, và rút 3D
xuống 2D. Nó tự hình thức hoá phần kiểm chứng được: packability
guillotine bằng DP chia đôi tập con đệ quy, packability tự do bằng
backtracking lưới nguyên đầy đủ (corner-point không đủ khi ràng buộc
phân biệt các hộp — xem mục bẫy), optimum exact theo tập con, ràng
buộc đỡ/dễ vỡ/trọng lượng/cân bằng (tâm khối lượng exact)/ưu tiên,
penalty tuyến tính theo mức vi phạm, decoder hoán vị chèn vào hình
chữ nhật trống kiểu guillotine, và ALNS trên hoán vị với 4 toán tử
phá (random/worst/related/segment), sửa bằng chèn lại vị trí tốt
nhất (có biến thể regret), trọng số thích ứng Fraction exact, chấp
nhận ngưỡng nguội tuyến tính. Ngẫu nhiên đều có seed cố định nên số
đếm tái lập được exact theo seed đã nêu.

## Phát hiện chính (benchmark 12 bảng, ~16 giây)

1. **Pinwheel**: bốn hộp 3x2 + một 1x1 lát kín 5x5 tự do (25/25)
   nhưng guillotine chỉ đạt 19/25 — không có đường cắt đầu tiên nào.
   Ngược lại census ngẫu nhiên gap thường bằng 0: 5x5 n=7 gap trung
   bình 7/100 (97/100 instance gap 0), 6x6 n=7 cỡ 2-4 trung bình
   13/40, 6x6 n=8 trung bình 1/8. Ràng buộc guillotine thảm khốc ở
   trường hợp xấu nhất, gần như miễn phí ở trường hợp điển hình.
2. **Xoay hộp** đáng giá trung bình 59/40 diện tích ở 5x5 và 7/4 ở
   6x6 (census n=6 cỡ 1-4); cấm xoay là ràng buộc đắt nhất trong các
   ràng buộc đã đo ở quy mô này.
3. **Đỡ (support)** tới mức đỡ đầy đủ (support_min=1) tốn 0 diện
   tích trong census 6x6 n=7 (trung bình giữ nguyên 169/5): sắp xếp
   lại hấp thụ hết. **Cân bằng tải** với trọng lượng ngẫu nhiên 1-20:
   dung sai 1 tốn 0, 1/2 tốn 0,25, cân bằng exact (tol=0) tốn
   139/4 -> 397/12. **Dễ vỡ** (nửa số hộp không được đè) cắn ở 9/20
   instance, trung bình 683/20 -> 331/10.
4. **Ưu tiên thắng diện tích**: 4x4 chứa một hộp 4x4 giá trị 10 hoặc
   bốn hộp 2x2 giá trị 9 mỗi hộp — optimum diện tích 16 cho giá trị
   10, optimum giá trị là 36.
5. **Penalty tăng dần chuyển nghiệm tại ngưỡng hữu tỉ exact**:
   instance chế tác (cap trọng lượng 15, optimum khả thi 19) —
   lambda <= 9/10 nghiệm phạt chọn diện tích 32 quá tải 11,
   9/10 < lambda <= 4 chọn diện tích 23 quá tải 1, lambda > 4 mới về
   nghiệm khả thi 19. Lịch penalty tăng quá chậm sẽ dừng ở nghiệm
   không khả thi; ngưỡng cần vượt là 4, không phải "một chút".
6. **Decoder hoán vị không mất optimum** trên 4 instance khó 6x6 n=8:
   max trên toàn bộ 40320 hoán vị bằng optimum guillotine DP exact.
7. **ALNS chạm optimum exact**: census khó 6x6 n=8 cỡ 2-4, optimum
   trung bình 139/4, greedy 121/4; ALNS 5/10/20/40 vòng chạm optimum
   32/40, 34/40, 37/40, 40/40 lượt chạy.
8. **Ablation trung thực**: ở 6x6 ngân sách nhỏ, chọn toán tử đều
   (uniform) thắng trọng số thích ứng (20 vòng: uniform chạm 40/40,
   adaptive 37/40); ở 8x8 n=12 thì adaptive k=3/k=5 lấp đầy 64 ở 6/6
   instance, uniform 5/6, k=2 chỉ 3/6 — kích thước phá tối ưu phụ
   thuộc lớp instance, đúng động cơ hiệu chuẩn tham số của bài gốc.
   Lấy mẫu hoán vị ngẫu nhiên thuần cũng chạm optimum ở cùng số lần
   decode (~960) tại quy mô này: decoder gánh phần lớn công việc,
   cấu trúc ALNS chỉ trả công khi instance lớn/ràng buộc chặt hơn.
9. **Block gộp có bẫy độ hạt**: 5x5 với một 3x3 + bốn 2x2 optimum
   21, ép bốn 2x2 thành một block 4x4 duy nhất tụt còn 16. Bù lại
   đối xứng hộp giống hệt sụp không gian tìm kiếm: tập con 2^n so với
   đếm n+1, hoán vị n! so với 1 thứ tự block.

## Bẫy đã bắt khi làm lab

- **Corner-point không exact khi có ràng buộc**: đặt hộp đầu tiên
  (nặng nhất) vào góc là phá đối xứng sai — hộp nặng cần ở giữa để
  cân bằng exact. Backtracking phải chạy lưới nguyên đầy đủ, kèm
  memo trạng thái thất bại và phá đối xứng hộp giống hệt.
- **Cắt cụt tìm kiếm placement** (chỉ xét 200 placement đầu) làm
  optimum ràng buộc bị đánh giá thấp lặng lẽ; tìm kiếm phải chạy tới
  khi gặp placement thỏa predicate hoặc hết không gian.
- **So sánh ALNS với random không công bằng theo vòng lặp**: một
  vòng ALNS sửa bằng ~24 lần decode; phải so theo số decode.

## Chạy

```bash
python3 -m unittest discover -s tests   # 19 test
python3 benchmarks/bench.py             # 12 bảng exact, có seed
```

## Cấu trúc

- `guillotine_lab/__init__.py` — toàn bộ lab (Box/Placed, DP
  guillotine, backtracking tự do, ràng buộc, penalty, decoder, ALNS).
- `tests/test_guillotine.py` — 19 test, gồm pinwheel, ngưỡng penalty
  exact, cân bằng exact, ALNS chạm optimum.
- `benchmarks/bench.py` — 12 bảng số liệu trong README.

Giấy phép MIT.
