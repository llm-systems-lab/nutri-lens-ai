import { Flex, Grid, GridItem, Skeleton, SkeletonText } from "@chakra-ui/react";

/** Shimmering skeleton that mirrors the results dashboard layout. */
export function DashboardSkeleton() {
  return (
    <Grid templateColumns={{ base: "1fr", md: "220px 1fr" }} gap={6}>
      <GridItem>
        <Skeleton height="220px" borderRadius="2xl" startColor="surfaceSunken" endColor="app.border" />
      </GridItem>
      <GridItem>
        <Flex direction="column" gap={4}>
          <Flex gap={3}>
            <Skeleton height="28px" width="120px" borderRadius="full" startColor="surfaceSunken" endColor="app.border" />
            <Skeleton height="28px" width="90px" borderRadius="full" startColor="surfaceSunken" endColor="app.border" />
          </Flex>
          <Skeleton height="92px" borderRadius="2xl" startColor="surfaceSunken" endColor="app.border" />
          <SkeletonText noOfLines={3} spacing={3} skeletonHeight="3" />
        </Flex>
      </GridItem>
    </Grid>
  );
}
