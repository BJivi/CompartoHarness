package fixture

func acquire() int            { return 1 }
func normalize(value int) int { return value + 1 }
func publish(value int) int {
	result := value
	return result
}
