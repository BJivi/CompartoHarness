int invalid(int value) {
    if ((value > 0 && value < 10) || value == -1) {
        for (int index = 0; index < 3; index++) {
            if (index > 1) return index;
        }
    }
    return 0;
}