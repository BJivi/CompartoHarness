pub fn invalid(value: i32) -> i32 {
    if value > 0 && value < 10 || value == -1 {
        for index in 0..3 {
            if index > 1 {
                return index;
            }
        }
    }
    0
}
