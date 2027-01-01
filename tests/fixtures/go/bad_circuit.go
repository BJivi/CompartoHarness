package fixture

func invalid(value int) int {
	if value > 0 && value < 10 || value == -1 {
		for index := 0; index < 3; index++ {
			if index > 1 {
				return index
			}
		}
	}
	return 0
}
