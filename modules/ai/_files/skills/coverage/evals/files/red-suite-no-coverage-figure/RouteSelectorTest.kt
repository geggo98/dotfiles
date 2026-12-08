package com.example.routing

import kotlin.test.Test
import kotlin.test.assertEquals

class RouteSelectorTest {
    private val selector = RouteSelector(maxParcelKg = 30)

    @Test
    fun `heavy parcel goes to freight`() {
        assertEquals(Route.FREIGHT, selector.select(weightKg = 31, express = false))
    }

    @Test
    fun `parcel at limit stays on parcel route`() {
        assertEquals(Route.PARCEL, selector.select(weightKg = 30, express = false))
    }

    @Test
    fun `express parcel goes to courier`() {
        assertEquals(Route.COURIER, selector.select(weightKg = 5, express = true))
    }

    @Test
    fun `heavy express parcel goes to freight`() {
        assertEquals(Route.FREIGHT, selector.select(weightKg = 40, express = true))
    }
}
