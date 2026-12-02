# Nâng cấp thẻ FC Online

Công cụ Windows ghi lại vùng nhận diện và vị trí bấm trên cửa sổ game. Có thể chọn cấp hiện tại và mục tiêu trong khoảng **+1 đến +13**. Khi chạy, công cụ dùng hồ sơ đã ghi để chọn nguyên liệu, gửi lượt nâng cấp và đọc cấp thẻ sau lượt.

## Mở chương trình

1. Giải nén cả gói vào một thư mục. Cài [Python 3.10 trở lên cho Windows](https://www.python.org/downloads/windows/) với Tcl/Tk và Python Launcher.
2. Mở **Chay-Windows.cmd**. Lần đầu cần mạng để tải Pillow. Môi trường Python riêng và hồ sơ hiệu chỉnh được lưu trong `%LOCALAPPDATA%\FCUpgrade`.
3. Mở FC Online ở chế độ cửa sổ. Giữ cùng độ phân giải và tỷ lệ hiển thị khi ghi mẫu và chạy.

## Hiệu chỉnh một cấp

1. Trong tab **Hiệu chỉnh**, chọn **Cấp thẻ hiện tại**. Mở đúng thẻ cần nâng trong game.
2. Bấm **Chụp bước mới**, rồi chuyển sang game trong 5 giây. Trên ảnh xem trước, kéo khoanh vùng chữ hoặc biểu tượng xác nhận đúng màn hình. Chọn điểm trên nút hoặc ô nguyên liệu sẽ được bấm.
3. Làm lần lượt với các thao tác thực tế của bạn, chẳng hạn chọn từng ô nguyên liệu, **Tiếp theo**, rồi **Nâng cấp**. Ghi vùng nhận diện ở bước đầu có cấp thẻ hiện tại. Với các bước chọn phôi, khoanh dấu hiệu xác định đúng trạng thái danh sách. Công cụ bấm vào vị trí đã ghi nên thứ tự nguyên liệu trên màn hình cần đúng với hồ sơ.
4. Ghi mẫu **Thành công +1 cấp** và **Thất bại** từ các màn hình kết quả đã quan sát. Vùng thành công cần cho thấy **cấp thẻ mới**. Nếu bạn muốn công cụ tiếp tục sau khi thành công, bật **Click để đóng kết quả** và ghi điểm bấm nút **Tiếp**. Với trường hợp game tăng hai cấp, thêm mẫu **Thành công +2 cấp** nếu sử dụng nguyên liệu cùng loại có thể tạo kết quả đó. Nếu kết quả xuất hiện mà chưa có mẫu khớp, công cụ dừng.
5. Hiệu chỉnh các cấp từ mức bắt đầu đến ngay dưới mục tiêu. Dùng **Sao chép từ cấp trước** để lấy lại danh sách bước, rồi chụp lại các bước có dấu hiệu thay đổi. Cấp +13 là đích nên không cần ghi luồng thao tác cho cấp này.

Ưu tiên vùng nhỏ, rõ chữ và ít hiệu ứng động.

## Số phôi theo cấp đích

Trong tab **Quy tắc phôi**, đặt số phôi từ 1 đến 5 cho từng cấp đích **+2 đến +13**. Có thể điền cùng một số cho cả bảng. Ví dụ, hàng **+7** áp dụng cho lượt nâng từ **+6 lên +7**.

Khi ghi hoặc chụp lại một bước bấm vào ô nguyên liệu, đánh dấu **Chọn phôi**. Khi bật áp dụng bảng, chương trình đếm các bước đã đánh dấu và kiểm tra số lượng cho mọi cấp trong lượt chạy trước khi gửi thao tác chuột. Nếu thiếu hoặc thừa bước, nhật ký sẽ chỉ ra cấp cần chỉnh. Bảng kiểm tra các bước trong hồ sơ. Vị trí và thứ tự nguyên liệu vẫn lấy từ các bước đã ghi trên giao diện game.

Hồ sơ cũ vẫn có thể dùng. Các công tắc mới mặc định tắt.

## Chạy

Trong tab **Lượt chạy**, chọn **Thẻ hiện tại**, **Mức mục tiêu** và **Số lượt tối đa** (1–999). Chọn **Kiểm tra nhận diện** để thử khớp bước đầu mà không bấm chuột. Khi đã kiểm tra hồ sơ, chọn **Bắt đầu nâng cấp** và chuyển lại game sau khi công cụ thu nhỏ.

Chương trình dừng khi đạt mục tiêu, hết lượt, nhận diện kết quả thất bại (khi tắt Đập liên tục), mất cửa sổ game hoặc hết thời gian chờ một màn hình khớp. Nhấn **F8** để dừng. Nếu game tăng hai cấp vượt mức đích, nhật ký ghi mức thực tế và công cụ dừng sau kết quả đó. Cuối lượt chạy, nhật ký ghi tổng số lần thành công, thất bại và cấp cao nhất đạt được.

Bạn có thể bật **Âm báo kết quả** và **Lưu ảnh kết quả**. Ảnh thành công hoặc thất bại được lưu dưới dạng PNG trong `%LOCALAPPDATA%\FCUpgrade\results`. Nhật ký hiển thị đường dẫn của ảnh.

## Đập liên tục

Bật **Đập liên tục** để công cụ không dừng khi thất bại. Sau mỗi lần thất bại, công cụ bấm đóng thông báo, chờ thông báo biến mất, đọc lại cấp thẻ rồi nâng tiếp từ cấp đó cho đến khi đạt mục tiêu hoặc hết số lượt.

1. Chọn **Dừng nếu tụt dưới**, ví dụ +5. Cần hiệu chỉnh đủ mọi cấp từ mức này đến ngay dưới mục tiêu (ví dụ +5 đến +7 khi mục tiêu là +8).
2. Ở mỗi cấp, chụp lại mẫu **Thất bại**, bật **Click để đóng kết quả** và chọn nút đóng thông báo.
3. Công cụ đọc cấp thẻ bằng **bước đầu** của từng cấp, nên vùng nhận diện bước đầu phải chứa con số cấp thẻ và khác nhau giữa các cấp. Nếu hai cấp giống nhau, chương trình báo lỗi trước khi bấm.
4. Nếu thẻ tụt dưới mức đã chọn, không cấp nào khớp và công cụ dừng.

> Lưu ý: tự động hóa thao tác có thể vi phạm điều khoản của game. Tự cân nhắc rủi ro tài khoản và theo dõi số BP/phôi tiêu hao.

Bản này cần hồ sơ được ghi từ giao diện của bạn. Chưa kèm mẫu hình ảnh FC Online. Phần xử lý đã được thử với màn hình mô phỏng. Thao tác chuột và chụp cửa sổ vẫn cần kiểm tra trên Windows với game đang mở.

[Giới thiệu hệ thống nâng cấp +13 của Garena](https://fconline.garena.vn/he-thong-nang-cap-2/)
